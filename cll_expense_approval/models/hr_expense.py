# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models,api,Command, _
from odoo.exceptions import  UserError
from odoo.tools import email_split, float_repr, float_round, is_html_empty

class HrExpense(models.Model):
    _inherit = 'hr.expense'

    sheet_id = fields.Many2one('hr.expense.sheet', string='Expense Sheet',copy=False)
    use_approval = fields.Boolean(string="Use Approval", compute="_compute_use_approval")
    visiting_professional_id = fields.Many2one(
        'hr.visiting.professional',
        string='Visiting Professional',
        ondelete='restrict', tracking=True
    )

    def _get_approval_rule(self):
        return  self.env.company.expense_sheet_approval

    def _compute_use_approval(self):
        for expense in self:
            rule = expense._get_approval_rule()
            if rule:
                expense.use_approval = True
                continue
            expense.use_approval = False

    def action_submit(self):
        if self._get_approval_rule() and not self.env.context.get('from_sheet'):
            return self.get_expenses_to_submit()
        elif not self._get_approval_rule():
            super().action_submit()
        else:
            user = self.env.user
            for expense in self:
                if user.employee_id != expense.employee_id and not expense.can_approve:
                    raise UserError(_("You do not have the required permission to submit this expense."))
                if not expense.manager_id:
                    expense.sudo().manager_id = expense._get_default_responsible_for_approval()
            expenses_autovalidated = self.filtered(lambda expense: expense._can_be_autovalidated())
            (self - expenses_autovalidated).approval_state = 'submitted'
            # if expenses_autovalidated:  # Note, this will and should bypass the duplicate check. May be changed later
            #     expenses_autovalidated._do_approve()
            # self.sudo().update_activities_and_mails()


    def _get_default_expense_sheet_values(self):
        # If there is an expense with total_amount == 0, it means that expense has not been processed by OCR yet
        expenses_with_amount = self.filtered(lambda expense: (
            expense.currency_id.is_zero(expense.total_amount_currency)
            or expense.company_currency_id.is_zero(expense.total_amount)
            or expense.product_id
        ))


        if any(expense.state != 'draft' or expense.sheet_id for expense in expenses_with_amount):
            raise UserError(_("You cannot report twice the same line!"))
        if not expenses_with_amount:
            raise UserError(_("You cannot report the expenses without amount!"))
        if len(expenses_with_amount.mapped('employee_id')) != 1:
            raise UserError(_("You cannot report expenses for different employees in the same report."))
        if any(not expense.product_id for expense in expenses_with_amount):
            raise UserError(_("You can not create report without category."))
        if len(self.company_id) != 1:
            raise UserError(_("You cannot report expenses for different companies in the same report."))

        # Check if two reports should be created
        own_expenses = expenses_with_amount.filtered(lambda x: x.payment_mode == 'own_account')
        company_expenses = expenses_with_amount - own_expenses
        create_two_reports = own_expenses and company_expenses

        sheets = (own_expenses, company_expenses) if create_two_reports else (expenses_with_amount,)
        values = []

        # We use a fallback name only when several expense sheets are created,
        # else we use the form view required name to force the user to set a name
        for todo in sheets:
            # paid_by = 'company' if todo[0].payment_mode == 'company_account' else 'employee'

            values.append({
                'company_id': self.company_id.id,
                'employee_id': self[0].employee_id.id,
                'expense_ids': [Command.set(todo.ids)],
                'state': 'draft',

            })
        return values

    def get_expenses_to_submit(self):
        # if there ere no records selected, then select all draft expenses for the user

        if self:
            expenses = self.filtered(lambda expense: expense.state == 'draft' and not expense.sheet_id and expense.is_editable)
        else:
            expenses = self.env['hr.expense'].search([
                ('state', '=', 'draft'),
                ('sheet_id', '=', False),
                ('employee_id', '=', self.env.user.employee_id.id),
            ]).filtered(lambda expense: expense.is_editable)

        if not expenses:
            raise UserError(_('You have no expense to report'))
        return expenses.action_submit_expenses()

    def _create_sheets_from_expense(self):
        if self.filtered(lambda expense: not expense.is_editable):
            raise UserError(_('You are not authorized to edit this expense.'))
        sheets = self.env['hr.expense.sheet'].create(self._get_default_expense_sheet_values())
        return sheets

    def action_submit_expenses(self):
        sheets = self._create_sheets_from_expense()
        return {
            'name': _('New Expense Reports'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'context': self.env.context,
            'views': [[False, "list"], [False, "form"]] if len(sheets) > 1 else [[False, "form"]],
            'domain': [('id', 'in', sheets.ids)],
            'res_id': sheets.id if len(sheets) == 1 else False,
            'target': 'current',
        }

    def action_view_sheet(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'views': [[False, "form"]],
            'res_model': 'hr.expense.sheet',
            'target': 'current',
            'res_id': self.sheet_id.id
        }

    def _do_refuse(self, reason):
        if self._get_approval_rule():
            draft_moves_sudo = self.sudo().account_move_id.filtered(lambda move: move.state == 'draft')
            if self.sudo().account_move_id - draft_moves_sudo:
                raise UserError(_("You cannot cancel an expense linked to a posted journal entry"))

            if draft_moves_sudo:
                draft_moves_sudo.unlink()  # Else we have lingering moves

            self.approval_state = 'refused'
        else:
            super()._do_refuse(reason)

    def _prepare_move_vals(self):
        vals = super()._prepare_move_vals()
        # if self.is_multiple_currency:
        #     vals.update({'currency_rate': self[0].currency_rate})
        if facility := self.mapped('facility_id')[:1]:
            vals['facility_id'] = facility.id
        return vals

    def _prepare_payments_vals(self):
        move_vals, payment_vals = super()._prepare_payments_vals()
        if facility := self.mapped('facility_id')[:1]:
            move_vals['facility_id'] = payment_vals['facility_id'] = facility.id
        return move_vals, payment_vals

    def _prepare_move_lines_vals(self):
        vals = super()._prepare_move_lines_vals()
        vals.update({'price_unit': self.total_amount_currency})
        return vals


    def _prepare_receipts_vals(self):
        return_vals = []
        for employee_sudo, expenses_sudo in self.sudo().grouped('employee_id').items():
            attachments_data = [
                Command.create(attachment.copy_data({'res_model': 'account.move', 'res_id': False, 'raw': attachment.raw})[0])
                for attachment in expenses_sudo.attachment_ids
            ]
            multiple_expenses_name = _("Expenses of %(employee)s", employee=employee_sudo.name)
            move_ref = expenses_sudo.name if len(expenses_sudo) == 1 else multiple_expenses_name
            return_vals.append({
            **expenses_sudo._prepare_move_vals(),
                'ref': move_ref,
                'move_type': 'in_receipt',
                'partner_id': employee_sudo.work_contact_id.id,
                'commercial_partner_id': employee_sudo.user_partner_id.id,
                'currency_id': expenses_sudo[0].currency_id.id,
                'currency_rate': expenses_sudo[0].currency_rate,
                'company_id': expenses_sudo.company_id.id,
                'line_ids': [Command.create(expense_sudo._prepare_move_lines_vals()) for expense_sudo in expenses_sudo],
                'partner_bank_id': employee_sudo.primary_bank_account_id.id,
                'attachment_ids': attachments_data,
            })
        return return_vals


