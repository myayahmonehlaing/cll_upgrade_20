# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrLeave(models.Model):
    _name = "hr.leave"
    _inherit = ["hr.leave", "approval.mixin"]

    state = fields.Selection(
        selection_add=[('draft', 'Draft'),('submit', 'Submitted for Approval'),('confirm',),('cancel', 'Cancelled'),('refuse',)],
        string="Status",
        store=True,
        tracking=True,
        copy=False,
        readonly=False,
        default="draft",
        help="The status is set to 'To Submit', when a time off request is created."
        + "\nThe status is 'To Approve', when time off request is confirmed by user."
        + "\nThe status is 'Refused', when time off request is refused by manager."
        + "\nThe status is 'Approved', when time off request is approved by manager.",
    )
    payslip_state = fields.Selection([
        ('normal', 'To compute in next payslip'),
        ('done', 'Computed in current payslip'),
        ('blocked', 'To defer to next payslip')], string='Payslip State',
        copy=False, default='done', required=True, tracking=True)
    can_edit = fields.Boolean(compute="_compute_can_edit")
    can_cancel = fields.Boolean(string="Can Cancel" , compute="_compute_can_cancel" )
    approval_condition_ids = fields.Many2many(
        "approval.condition",compute="_compute_approval_condition_ids",store=True,
    )

    approval_activity = "cll_hr_approval.mail_activity_time_off_approval"

    def write(self, values):
        for record in self:
            if record.state == 'submit' and 'work_entry_type_id' in values:
                old_holiday_status = record.work_entry_type_id
                new_holiday_status = self.env['hr.leave.type'].browse(values['work_entry_type_id'])

                if old_holiday_status.leave_approval_id != new_holiday_status.leave_approval_id:
                    raise UserError(_(
                        "You can only change leave type within the same approval condition.\n"
                    ))

        return super().write(values)

    @api.depends("work_entry_type_id","state")
    def _compute_approval_condition_ids(self):
        approval_condition_ids = self.env["approval.condition"]
        for leave in self:
            if leave.state != 'draft':
                continue
            if leave.work_entry_type_id:
                approval_condition_ids |= leave.work_entry_type_id.leave_approval_id
            leave.approval_condition_ids = approval_condition_ids

    def _compute_can_cancel(self):
        for leave in self:
            leave.can_cancel = (( leave.create_uid == self.env.user ) and
                not any(leave.approver_ids.filtered(lambda approver: approver.status == 'approve')))


    def _compute_can_edit(self):
        for leave in self:
            leave.can_edit = (leave.state in ['draft', 'submit'] and (
                    (leave.create_uid == self.env.user and
                     not any(
                         leave.approver_ids.filtered(lambda approver: approver.status == 'approve')))
                    or self.env.user.has_group("hr_holidays.group_hr_holidays_manager")
            ))

    def action_submit(self):
        self = self.with_context(leave_fast_create=True)
        record = super().action_submit()
        return record

    @api.model
    def default_get(self, fields_list):
        """Overwrite for default value of company setting approval usage flag"""
        record = super().default_get(fields_list)
        if "use_approval" in fields_list:
            record["use_approval"] = True
        return record

    def _compute_use_approval(self):
        """Compute whether to use approval workflow based on company settings"""
        for leave in self:
            leave.use_approval = True

    def action_draft(self):
        """Action to reset the request to draft state."""
        for leave in self.sudo():
            leave.do_reset_approval()
            leave.state = "draft"

    def action_approve(self, check_state=True):
        current_employee = self.env.user.employee_id
        leave_to_approve = self.env['hr.leave']
        leave_to_validate = self.env['hr.leave']
        # for leave in self:
        #     if check_state and leave.can_validate or not check_state and leave.validation_type != "both":
        #         leave_to_validate += leave
        #     elif check_state and leave.can_approve or not check_state and leave.validation_type == 'both':
        #         leave_to_approve += leave
        #     else:
        #         raise UserError(self.env._('You cannot approve this leave.'))
        leave_to_approve.write({'state': 'validate1', 'first_approver_id': current_employee.id})
        # leave_to_validate._action_validate(check_state)
        if not self.env.context.get('leave_fast_create'):
            self.activity_update()
        return True


    def _get_next_states_by_state(self):
        self.ensure_one()
        is_officer = self.env.user.has_group('hr_holidays.group_hr_holidays_user')
        state_result =  super()._get_next_states_by_state()
        state_result['submit'] = set()
        if is_officer:
            state_result['submit'].update({'validate', 'refuse'})
        return state_result


    def get_final_approve_state(self):
        states = super().get_final_approve_state()
        states.add("validate")
        return states

    def action_approver_approve(self):
        """Action to approve approver status"""
        for leave in self.filtered(lambda s: s.state == "submit"):
            record = leave.action_approve()
            if record:
                leave.write(
                    {
                        "state": "validate",
                        "approval_date": fields.Date.context_today(leave),
                    }
                )
                leave._validate_leave_request()

    def do_refuse(self, reason, approver=None):
        record = super().do_refuse(reason, approver=approver)
        self.write({"remark": reason})
        return record

    def _action_user_cancel(self, reason):
        super()._action_user_cancel(reason)
        for leave in self:
            if leave.approver_ids.filtered(lambda approver: approver.status == 'approve'):
                raise UserError(_("You cannot cancel this request because at least one approver has already approved it."))
            leave.do_reset_approval()
            leave.state = "cancel"

    @api.depends('holiday_status_id')
    def _compute_state(self):
        return

    # def _check_approval_update(self, state):
    #     """ Check if target state is achievable. """
    #     if self.env.is_superuser():
    #         return
    #
    #     current_employee = self.env.user.employee_id
    #     is_officer = self.env.user.has_group('hr_holidays.group_hr_holidays_user')
    #     is_manager = self.env.user.has_group('hr_holidays.group_hr_holidays_manager')
    #
    #     for holiday in self:
    #         val_type = holiday.validation_type
    #
    #         if not is_manager and state != 'confirm':
    #             if state == 'draft':
    #                 if holiday.state == 'refuse':
    #                     raise UserError(_('Only a Time Off Manager can reset a refused leave.'))
    #                 if holiday.date_from and holiday.date_from.date() <= fields.Date.today():
    #                     raise UserError(_('Only a Time Off Manager can reset a started leave.'))
    #                 if holiday.employee_id != current_employee:
    #                     raise UserError(_('Only a Time Off Manager can reset other people leaves.'))
    #             elif state == 'cancel':
    #                 continue
    #             else:
    #                 if val_type == 'no_validation' and current_employee == holiday.employee_id and (is_officer or is_manager):
    #                     continue
    #                 # use ir.rule based first access check: department, members, ... (see security.xml)
    #                 holiday.check_access_rule('write')
    #
    #                 # This handles states validate1 validate and refuse
    #                 if holiday.employee_id == current_employee\
    #                         and self.env.user != holiday.employee_id.leave_manager_id\
    #                         and not is_officer:
    #                     raise UserError(_('Only a Time Off Officer or Manager can approve/refuse its own requests.'))
    #
    #                 if (state == 'validate1' and val_type == 'both') and holiday.holiday_type == 'employee':
    #                     if not is_officer and self.env.user != holiday.employee_id.leave_manager_id:
    #                         raise UserError(_('You must be either %s\'s manager or Time off Manager to approve this leave') % (holiday.employee_id.name))
    #
    #                 if (state == 'validate' and val_type == 'manager')\
    #                         and self.env.user != (holiday.employee_id | holiday.sudo().employee_ids).leave_manager_id\
    #                         and not is_officer:
    #                     if holiday.employee_id:
    #                         employees = holiday.employee_id
    #                     else:
    #                         employees = ', '.join(holiday.employee_ids.filtered(lambda e: e.leave_manager_id != self.env.user).mapped('name'))
    #                     raise UserError(_('You must be %s\'s Manager to approve this leave', employees))
    #
    #                 if not is_officer and (state == 'validate' and val_type == 'hr') and holiday.holiday_type == 'employee':
    #                     raise UserError(_('You must either be a Time off Officer or Time off Manager to approve this leave'))


    def action_cancel(self):
        for leave in self:
            if leave.approver_ids.filtered(lambda approver: approver.status == 'approve'):
                raise UserError(
                    _("You cannot cancel this request because at least one approver has already approved it."))
            leave.do_reset_approval()
            leave.state = "cancel"

    def action_back_to_approval(self):
        self.do_reset_approval()
        return super(HrLeave, self).action_back_to_approval()