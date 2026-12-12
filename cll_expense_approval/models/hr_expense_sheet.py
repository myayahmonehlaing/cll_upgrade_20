# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models,api,Command, _
from odoo.exceptions import  UserError
from markupsafe import Markup

class HrExpenseSheet(models.Model):
    _name = 'hr.expense.sheet'
    _inherit = ['approval.mixin','mail.activity.mixin','mail.thread.main.attachment']
    _description = "Expense Sheet"
    _order = "name desc,date desc, id desc"

    approval_activity = 'cll_expense_approval.mail_activity_data_expense_approval'

    name = fields.Char(string="Name", default="New", copy=False)
    date = fields.Datetime(string="Date", default=fields.Datetime.now(), copy=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submit', 'To Approve'),
        ('approved', 'Approved'),
        ('posted', 'Posted'),
        ('done', 'Paid'),
        ('refused', 'Refused'),
        ('cancel', 'Cancelled')
    ], string='Status', readonly=True, compute='_compute_state', store=True, index=True, copy=False, default='draft', tracking=True)

    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string="Employee",
        readonly=False,
        required=True,
        index=True,
        default=lambda self: self.env.user.employee_id,
        domain=[('filter_for_expense', '=', True)],
        tracking=True,
    )
    user_id = fields.Many2one('res.users', string='Responsible', default=lambda self: self.env.user)
    department_id = fields.Many2one(
        comodel_name='hr.department',
        string="Department",
        compute='_compute_from_employee_id', store=True,
        copy=False,
    )
    manager_id = fields.Many2one(
        comodel_name='res.users',
        string="Manager",
        compute='_compute_from_employee_id', store=True,
        domain=lambda self: [('share', '=', False), '|', ('employee_id.expense_manager_id', 'in', self.env.user.id), ('all_group_ids', 'in', self.env.ref('hr_expense.group_hr_expense_team_approver').ids)],
        copy=False,
        tracking=True,
    )
    description = fields.Text(string="Description")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    applied_date = fields.Datetime(string="Applied Date")
    expense_ids = fields.One2many('hr.expense', 'sheet_id', string='Expense',
                                 copy=False)
    account_move_ids = fields.Many2many(
        string="Journal Entries",
        comodel_name='account.move',compute='_compute_account_move', readonly=True,store=True
    )
    company_currency_id = fields.Many2one(
        comodel_name='res.currency',
        related='company_id.currency_id',
        string="Report Company Currency"
    )

    total_amount = fields.Monetary(
        string="Total",
        currency_field='company_currency_id',
        compute='_compute_amount', store=True, readonly=True,
        tracking=True,
    )
    untaxed_amount = fields.Monetary(
        string="Untaxed Amount",
        currency_field='company_currency_id',
        compute='_compute_amount', store=True, readonly=True,
    )
    total_tax_amount = fields.Monetary(
        string="Taxes",
        currency_field='company_currency_id',
        compute='_compute_amount', store=True, readonly=True,
    )

    can_reset = fields.Boolean(string='Can Reset', compute='_compute_can_reset')
    advance_id = fields.Many2one('account.move', string="Employee Advance",
                                         domain=[('move_type', '=', 'in_invoice'),
                                                 ('is_employee_advance', '=', True)])

    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string="Currency",
        compute='_compute_currency_id', store=True, readonly=True,
    )
    company_currency_id = fields.Many2one(
        comodel_name='res.currency',
        related='company_id.currency_id',
        string="Report Company Currency"
    )
    facility_id = fields.Many2one(
        comodel_name='res.facility',
        string="Facility",
    )
    use_facility = fields.Boolean(compute='_compute_use_facility')
    attachment_ids = fields.One2many(
        comodel_name='ir.attachment',
        inverse_name='res_id',
        domain="[('res_model', '=', 'hr.expense.sheet')]",
        string='Attachments of expenses',
    )
    is_multiple_currency = fields.Boolean(
        string="Handle lines with different currencies",
        compute='_compute_is_multiple_currency',
    )
    currency_rate = fields.Float(compute='_compute_currency_rate', readonly=False,
                                 store=True, precompute=True)

    @api.constrains('expense_ids')
    def _check_expense_currency(self):
        for sheet in self:
            currencies = sheet.expense_ids.mapped('currency_id')
            if len(currencies) > 1:
                raise UserError(
                    _("All expenses in an expense report must have the same currency.")
                )

    @api.depends('expense_ids.currency_id', 'expense_ids.currency_rate')
    def _compute_currency_rate(self):
        for sheet in self:
            if sheet.expense_ids :
                sheet.currency_rate = sheet.expense_ids[:1].currency_rate
            else:
                sheet.currency_rate = 1 / self.env['res.currency']._get_conversion_rate(
                    from_currency=sheet.company_currency_id,
                    to_currency=sheet.currency_id,
                    company=sheet.company_id,
                    date=fields.Date.context_today(self),
                )

    @api.depends('expense_ids.currency_id')
    def _compute_is_multiple_currency(self):
        for sheet in self:
            sheet.is_multiple_currency = any(sheet.expense_ids.mapped('is_multiple_currency')) \
                                         or len(sheet.expense_ids.mapped('currency_id')) > 1

    @api.model
    def default_get(self, fields_list):
        """Overwrite for default value of company setting approval usage flag"""
        res = super().default_get(fields_list)
        if "use_approval" in fields_list:
            res["use_approval"] = self.env.company.expense_sheet_approval
        return res

    def _compute_use_approval(self):
        """Compute whether to use approval workflow based on company settings"""
        company_default = self.env.company.expense_sheet_approval
        for record in self:
            record.use_approval = (
                record.company_id.expense_sheet_approval
                if record.company_id
                else company_default
            )

    @api.depends('expense_ids.currency_id', 'company_currency_id')
    def _compute_currency_id(self):
        for sheet in self:
            if not sheet.expense_ids :
                sheet.currency_id = sheet.company_currency_id
            else:
                sheet.currency_id = sheet.expense_ids[:1].currency_id

    @api.depends('company_id')
    def _compute_use_facility(self):
        for record in self:
            record.use_facility = record.company_id.use_facility_code_to_determine_prefix

    @api.model_create_multi
    def create(self, vals_list):
        records = self.browse()
        for vals in vals_list:
            company_id = vals.get('company_id', self.default_get(['company_id'])['company_id'])
            self_comp = self.with_company(company_id)
            if vals.get('name', 'New') == 'New':
                vals['name'] = self_comp.env['ir.sequence'].next_by_code('hr.expense.sheet') or '/'
            records |= super(HrExpenseSheet, self_comp).create(vals)
        return records

    @api.depends('expense_ids.total_amount', 'expense_ids.tax_amount')
    def _compute_amount(self):
        for sheet in self:
            sheet.total_amount = sum(sheet.expense_ids.mapped('total_amount'))
            sheet.total_tax_amount = sum(sheet.expense_ids.mapped('tax_amount'))
            sheet.untaxed_amount = sheet.total_amount - sheet.total_tax_amount


    @api.depends('account_move_ids.payment_state', 'account_move_ids.state')
    def _compute_state(self):
        for sheet in self:
            moves = sheet.account_move_ids
        
            if not moves and not self.env.context.get('dynamic_unlink'):
                continue

            payment_states = set(moves.mapped('payment_state'))
            move_states = set(moves.mapped('state'))
            company_payment_states = set(moves.origin_payment_id.mapped('state'))

            if (payment_states == {'paid'} and move_states == {'posted'}) or company_payment_states == {'paid'}:
                sheet.state = 'done'
            elif not moves and self.env.context.get('dynamic_unlink'):
                sheet.state = 'approved'
            elif moves and move_states == {'draft'} or {'posted'}:
                sheet.state = 'posted'
            else:
                sheet.state = 'approved'

    @api.depends('expense_ids.account_move_id')
    def _compute_account_move(self):
        for sheet in self:
            sheet.account_move_ids = sheet.expense_ids.mapped('account_move_id')

    @api.depends('employee_id', 'employee_id.department_id')
    def _compute_from_employee_id(self):
        for sheet in self:
            sheet.department_id = sheet.employee_id.department_id.id
            sheet.manager_id = sheet.employee_id.expense_manager_id.id or False


    def action_approver_approve(self):
        """Approve approval state of expense sheet report"""
        return self.action_validate()


    def action_validate(self):
        self.expense_ids.with_context({'from_sheet': True}).action_submit()
        self.action_approval_done()

    def action_submit(self):
        for sheet in self:
            if not sheet.expense_ids:
                raise UserError(_("Please add at least one expense before submitting."))
            sheet.process_approval_create(amount=sheet.total_amount)
            sheet.state = "submit"
            # sheet.expense_ids.with_context({'from_sheet':True}).action_submit()

    def action_approval_done(self):
        result = self.expense_ids.action_approve()
        if isinstance(result, dict):
            self.expense_ids._do_approve()

        self.write({'state': 'approved'})

    def action_post(self):
        result = self.account_move_ids.action_post()
        if isinstance(result, dict):
            return result

    def action_apply(self):
        self.write({'state': 'posted', 'applied_date': fields.Datetime.now()})


    def action_draft(self):
        self.expense_ids.action_reset()
        self.write({'state': 'draft'})


    def action_refuse(self, reason, approver=None):
        super().action_refuse(reason, approver)
        self.expense_ids._do_refuse(reason)

    def _get_pending_state(self):
        return 'submit'


    @api.ondelete(at_uninstall=False)
    def _unlink_except_status_is_draft(self):
        for sheet in self:
            if sheet.state != 'draft':
                raise UserError(_("You can delete draft record only"))

    def action_open_account_move(self):
        self.ensure_one()

        if self.expense_ids[0].payment_mode == 'own_account':
            res_model = 'account.move'
            record_ids = self.account_move_ids
        else:
            res_model = 'account.payment'
            record_ids = self.account_move_ids.origin_payment_id

        return {
            'type': 'ir.actions.act_window',
            'res_model': res_model,
            'name': self.name,
            'view_mode': 'list,form',
            'domain': [('id', 'in', record_ids.ids)],
        }

    @api.depends('employee_id')
    def _compute_can_reset(self):
        for sheet in self:
            is_expense_user = sheet.employee_id.user_id == self.env.user
            sheet.can_reset = (
                    is_expense_user
                    and (
                            (sheet.state == 'submit' and
                             not  bool(sheet.approver_ids.filtered(lambda a: a.status == 'approve') )
                            or sheet.state == 'cancel'
                    )))


    def action_create_tracking_values(self):
        # ၁။ မူလ Function ကို ခေါ်ပါမယ်

        for sheet in self:
            moves = sheet.expense_ids.mapped('account_move_id')
            # if hasattr(sheet, 'account_move_id') and sheet.account_move_id:
            #     move = sheet.account_move_id
            # elif hasattr(sheet, 'account_move_ids') and sheet.account_move_ids:
            #     move = sheet.account_move_ids[0]

            if moves:
                # ၂။ System က အလိုအလျောက် ပို့လိုက်တဲ့ default messages ကို အရင်ရှာပါမယ်
                default_messages = moves.message_ids.sudo().sorted('id')

                # ၃။ ယာယီသိမ်းထားဖို့ List ထဲကို ထည့်ပါမယ်
                saved_default_msgs = []
                for d_msg in default_messages:
                    saved_default_msgs.append({
                        'body': d_msg.body,
                        'author_id': d_msg.author_id.id if d_msg.author_id else False,
                        'subtype_id': d_msg.subtype_id.id if d_msg.subtype_id else False,
                    })

                # ၄။ သိမ်းပြီးရင် မူလ messages တွေကို ဖျက်ပါမယ်
                default_messages.sudo().unlink()

                # 🎯 ပြင်ဆင်ချက် - Draft အဆင့်က Log တွေကို ဖယ်ထုတ်ပြီး To Submit/Submitted ကစတဲ့ Log တွေကိုပဲ စစ်ထုတ်ပါမယ်
                all_messages = sheet.message_ids.sudo().sorted('id')
                first_submit_id = None

                for msg in all_messages:
                    tracks = sheet.get_tracking_values_for_report(msg)
                    for track in tracks:
                        # Status က 'Submit' သို့မဟုတ် 'Submitted' ပါတဲ့ ပထမဆုံး Log ကို ရှာခြင်း
                        if 'Draft' in track['new_val'] or 'To Approve' in track['new_val']:
                            first_submit_id = msg.id
                            break
                    if first_submit_id:
                        break

                # တွေ့ရှိခဲ့လျှင် အဆိုပါ ID မှစ၍ နောက်ပိုင်း Log များကိုသာ ယူပါမည်
                if first_submit_id:
                    filtered_messages = all_messages.filtered(lambda m: m.id >= first_submit_id)
                else:
                    filtered_messages = all_messages

                # ၅။ စစ်ထုတ်ထားသော (Filtered) Expense Log များကိုသာ Move ဆီ ကူးထည့်ပါမယ်
                for msg in filtered_messages:
                    body_content = msg.body or ""
                    tracking_content = ""

                    if msg.tracking_value_ids:

                        for track in msg.tracking_value_ids:
                            field_name = getattr(track, 'field_string', getattr(track, 'field_desc', ''))
                            if not field_name and hasattr(track, 'field_id') and track.field_id:
                                field_name = track.field_id.field_description
                            if not field_name:
                                field_name = 'Status / Field'

                            old_val = str(
                                getattr(track, 'old_value_float', '') or getattr(track, 'old_value_datetime', '') or
                                getattr(track, 'old_value_char', '') or getattr(track, 'old_value_text',
                                                                                '') or getattr(
                                    track, 'old_value_integer', '') or '')
                            new_val = str(
                                getattr(track, 'new_value_float', '') or getattr(track, 'new_value_datetime', '') or
                                getattr(track, 'new_value_char', '') or getattr(track, 'new_value_text',
                                                                                '') or getattr(
                                    track, 'new_value_integer', '') or '')



                    full_log_body = ""
                    if body_content and body_content.strip() != "<p></p>":
                        full_log_body += body_content
                    if tracking_content:
                        full_log_body += tracking_content

                    if full_log_body:
                        # ခေါင်းစဉ်မှာ မူရင်း Author နဲ့ မူရင်း Date-Time အမှန် ပေါ်စေရန် context ဖြင့် တွန်းပို့ခြင်း
                        move_ctx = moves.with_context(
                            mail_create_nolog=True,
                            mail_create_nosubscribe=True,
                            tracking_disable=True
                        )

                        author_id = msg.author_id.id if msg.author_id else False

                        for m_ctx in move_ctx:
                            m_ctx.message_post(
                                body=Markup(full_log_body),
                                subtype_xmlid='mail.mt_note',
                                author_id=author_id,
                                date=msg.date
                            )

                # ၆။ ခုနက ဖျက်လိုက်တဲ့ "Expense entry created from..." စာသားကို နောက်ဆုံးမှ အသစ်ပြန်တင်ပေးပါမယ်။
                for saved_data in saved_default_msgs:
                    for move in moves:
                        move.message_post(
                            body=saved_data['body'],
                            author_id=saved_data['author_id'],
                            subtype_id=saved_data['subtype_id']
                        )


    def get_tracking_values_for_report(self, msg):
        tracks = []
        if msg.tracking_value_ids:
            for track in msg.tracking_value_ids:
                field_name = track.field_id.field_description if track.field_id else 'Status'
                old_val = str(
                    getattr(track, 'old_value_float', '') or getattr(track, 'old_value_datetime', '') or
                    getattr(track, 'old_value_char', '') or getattr(track, 'old_value_text', '') or getattr(
                        track, 'old_value_integer', '') or '')
                new_val = str(getattr(track, 'new_value_float', '') or getattr(track, 'new_value_datetime', '') or
                              getattr(track, 'new_value_char', '') or getattr(track, 'new_value_text', '') or getattr(
                    track, 'new_value_integer', '') or '')

                tracks.append({
                    'field_name': field_name,
                    'old_val': old_val,
                    'new_val': new_val
                })
        return tracks

    def get_filtered_report_messages(self):
        self.ensure_one()
        messages = self.message_ids.sudo().sorted('id')

        first_submit_id = None
        for msg in messages:
            tracks = self.get_tracking_values_for_report(msg)
            for track in tracks:
                if 'Submit' in track['new_val']:
                    first_submit_id = msg.id
                    break
            if first_submit_id:
                break

        if first_submit_id:
            valid_msgs = messages.filtered(lambda m: m.id >= first_submit_id)
        else:
            valid_msgs = messages

        return valid_msgs.sorted('id', reverse=True)

