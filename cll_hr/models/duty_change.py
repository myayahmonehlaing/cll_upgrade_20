import pytz
from datetime import datetime, time, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import html_escape


class DutyChange(models.Model):
    _name = "duty.change"
    _description = "Duty Swap / Change Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"
    _check_company_auto = True

    display_name = fields.Char(string="Reference", compute="_compute_display_name", store=True)
    company_id = fields.Many2one("res.company",string="Company",required=True,
        index=True,default=lambda self: self.env.company,)
    request_type = fields.Selection(
        [("shift_swap", "Shift Swap"), ("shift_change", "Shift Change"),("off_day_swap","Off-Day Swap")],
        string="Swap Request Type",
        default="shift_swap",
        required=True,
        tracking=True,
    )
    swap_type = fields.Selection(
        [("swap", "Swap"), ("change", "Change"),("off_day", "Off-Shift Swap")],
        string="Swap Type",
        default="swap",
        required=True,
    )
    # Checkbox versions of swap_type (not stored)
    is_swap = fields.Boolean(string="Swap", compute="_compute_swap_flags", readonly=False)
    is_off_swap = fields.Boolean(string="Off-Day Swap", compute="_compute_swap_flags", readonly=False)
    is_change = fields.Boolean(string="Change", compute="_compute_swap_flags", readonly=False)

    def _default_employee(self):
        return (self.env.user.employee_id
                or self.env["hr.employee"].search(
                    [("user_id", "=", self.env.uid)], limit=1))

    employee_id = fields.Many2one("hr.employee",string="Employee",required=True,tracking=True,
                                  default=_default_employee,check_company=True)
    original_date = fields.Date(required=True, tracking=True)
    original_shift_id = fields.Many2one(comodel_name="planning.slot",compute="_compute_original_shift_id",string="Original Shift Details",
                                        store=True,readonly=False,check_company=True,domain="[('id', 'in', available_slot_ids)]")
    available_slot_ids = fields.Many2many("planning.slot",compute="_compute_available_slot_ids",string="Available Slots")
    target_available_slot_ids = fields.Many2many("planning.slot", compute="_compute_target_available_slot_ids",string="Target Available Slots")
    target_date = fields.Date(required=True, tracking=True)
    target_shift_id = fields.Many2one("planning.slot.template", string="Target Shift Details")
    target_slot_id = fields.Many2one("planning.slot",string="Target Shift Details",compute="_compute_target_slot_id",
                                     store=True,readonly=False,check_company=True,domain="[('id', 'in', target_available_slot_ids)]")
    role_id = fields.Many2one("planning.role",string="Role",compute="_compute_target_slot_id", store=True, readonly=False)
    preview = fields.Html(compute="_compute_preview",sanitize=False, store=True)
    description = fields.Text(string="Description", copy=True, tracking=True)
    remark = fields.Text(string="Refused Reason", tracking=True, copy=False)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("done", "Done"),
            ("refuse", "Refused"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        default="draft",
        tracking=True,
        copy=False,
    )
    can_approve = fields.Boolean(compute="_compute_can_approve")


    @api.depends("employee_id", "original_date", "target_date")
    def _compute_display_name(self):
        for rec in self:
            date = str(rec.original_date)
            rec.display_name = " - ".join(filter(None, [rec.employee_id.name, date]))

    @api.onchange("employee_id")
    def _onchange_employee_company(self):
        if self.employee_id.company_id:
            self.company_id = self.employee_id.company_id

    @api.depends("original_date", "target_date","employee_id","employee_id.resource_id")
    def _compute_available_slot_ids(self):
        for rec in self:
            rec.available_slot_ids = rec._get_shift_on(rec.employee_id, rec.original_date)

    @api.depends("employee_id", "employee_id.resource_id", "target_date","swap_type")
    def _compute_target_available_slot_ids(self):
        for rec in self:
            if rec.swap_type in ("swap", "off_day"):
                rec.target_available_slot_ids = rec._get_shift_on( rec.employee_id, rec.target_date)
            else:
                rec.target_available_slot_ids = self.env["planning.slot"]

    @api.depends("available_slot_ids")
    def _compute_original_shift_id(self):
        for rec in self:
            if rec.original_shift_id not in rec.available_slot_ids:
                rec.original_shift_id = rec.available_slot_ids[:1]

    @api.model
    def _get_off_role(self):
        role_model = self.env["planning.role"]
        role = role_model.search([("name", "=", "Off")],limit=1,)
        if not role:
            role = role_model.create({"name": "Off"})
        return role

    @api.depends("target_available_slot_ids", "target_date", "request_type")
    def _compute_target_slot_id(self):
        for rec in self:
            if rec.target_slot_id and rec.target_slot_id in rec.target_available_slot_ids:
                slot = rec.target_slot_id
            else:
                slot = rec.target_available_slot_ids[:1]

            rec.target_slot_id = slot

            if slot:
                rec.role_id = slot.role_id
            elif rec.request_type == "off_day_swap" and rec.target_date:
                rec.role_id = self._get_off_role()
            else:
                rec.role_id = False

    def _get_shift_on(self, employee, date):
        """Return the planning.slot records of `employee` on `date`."""
        if not (employee and date):
            return self.env["planning.slot"]
        tz = pytz.timezone(employee.tz or self.env.user.tz or "UTC")
        day_start = tz.localize(datetime.combine(date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        day_end = tz.localize(datetime.combine(date, time.max)).astimezone(pytz.utc).replace(tzinfo=None)

        domain = [
            ("resource_id", "=", employee.resource_id.id),
            ("start_datetime", "<=", day_end),
            ("end_datetime", ">=", day_start),
            ("role_id", "!=", False),
        ]
        if employee.company_id:
            domain.append(("company_id", "=", employee.company_id.id))
        slots = self.env["planning.slot"].search(domain, order="start_datetime")
        return  slots

    @api.depends("swap_type")
    def _compute_swap_flags(self):
        for rec in self:
            rec.is_swap = rec.swap_type == "swap"
            rec.is_off_swap = rec.swap_type == "off_day"
            rec.is_change = rec.swap_type == "change"

    def _compute_can_approve(self):
        for rec in self:
            rec.can_approve = self.env.user.has_group("cll_hr.access_attendance_request")

    def _compute_first_approve(self):
        for rec in self:
            rec.first_approve = self.env.user.has_group("cll_hr.group_first_approval_access")

    def _get_target_display(self):
        self.ensure_one()
        if self.is_swap:
            return self.target_slot_id.display_name or ""
        elif self.is_off_swap:
            return self.role_id.display_name or "Off"
        elif self.is_change:
            return self.target_shift_id.display_name or ""


    @api.depends("request_type", "original_date", "target_date",
                 "original_shift_id", "target_shift_id","target_slot_id")
    def _compute_preview(self):
        for rec in self:
            if not rec.original_date or not rec.target_date:
                rec.preview = False
                continue

            o = html_escape(rec.original_shift_id.display_name or "-")
            t = html_escape(rec._get_target_display())

            if rec.request_type == "shift_swap" and rec.is_swap:
                rec.preview = "<b>%s:</b> %s <br/><b>%s:</b> %s" % (
                    rec.original_date, t, rec.target_date, o)
            elif rec.request_type == "off_day_swap" and rec.is_off_swap:
                rec.preview = "<b>%s:</b> %s <br/><b>%s:</b> %s" % (
                    rec.original_date, t, rec.target_date, o)
            else:
                rec.preview = "<b>%s:</b> [%s]" % (rec.original_date, t)

    # Onchange
    @api.onchange("is_swap")
    def _onchange_is_swap(self):
        if self.is_swap:
            self.swap_type = "swap"
            self.request_type = "shift_swap"
        elif self.swap_type == "swap":
            self.swap_type = "change"
            self.request_type = "shift_change"

    @api.onchange("is_change")
    def _onchange_is_change(self):
        if self.is_change:
            self.swap_type = "change"
            self.request_type = "shift_change"
        elif self.swap_type == "change":
            self.swap_type = "swap"
            self.request_type = "shift_swap"

    @api.onchange("is_off_swap")
    def _onchange_is_off_swap(self):
        if self.is_off_swap:
            self.swap_type = "off_day"
            self.request_type = "off_day_swap"
            # self.target_shift_id = False
            # self.target_slot_id = False

    @api.onchange("request_type")
    def _onchange_request_type(self):
        self.target_shift_id = False
        self.target_date = (self.original_date if self.request_type == "shift_change" else False)
        if self.request_type == "shift_swap":
            self.swap_type = "swap"
        elif self.request_type == "shift_change":
            self.swap_type = "change"
        elif self.request_type == "off_day_swap":
             self.swap_type = "off_day"

    @api.onchange("employee_id", "original_date")
    def _onchange_original(self):
        if self.request_type == "shift_change":
            self.target_date = self.original_date

    @api.onchange("employee_id", "target_date")
    def _onchange_target(self):
        if (self.request_type == "shift_swap" and self.employee_id and self.target_date):
            slots = self._get_shift_on(self.employee_id, self.target_date)
            self.target_shift_id = slots[:1].template_id

    # Constraints
    @api.constrains("request_type", "original_date", "target_date", "employee_id",
                    "original_shift_id", "target_shift_id","target_slot_id","role_id")
    def _check_request(self):
        for rec in self:
            if rec.request_type in ["shift_swap","off_day_swap"]:
                if rec.original_date == rec.target_date:
                    raise ValidationError(_(
                        "For a swap, the target date must differ from the original date."))
                if not rec.target_slot_id and not rec.role_id:
                    raise ValidationError(_(
                        "Both dates need an existing shift to swap."))
            else:
                if rec.target_date != rec.original_date:
                    raise ValidationError(_(
                        "For a change, the target date must equal the original date."))
                if not rec.target_shift_id:
                    raise ValidationError(_("Please select the new shift."))

    # Workflow
    def action_approve(self):
        if self.state == "confirm":
            self.state = "approve1"
        return

    def action_validate(self):
        if self.state == "approve1":
            self.state = "approve"
            self._apply_to_schedule()
            self._refresh_attendance_metrics()

    def action_refuse(self):
        if self.state != "refuse":
            self.state = "refuse"
        return

    def action_cancel(self):
        if self.state == "done":
            self.state = "cancel"
        return

    @api.constrains("request_type", "target_slot_id")
    def _check_off_day_swap_target(self):
        for rec in self:
            if rec.request_type == "off_day_swap" and rec.target_slot_id:
                off_role = rec._get_off_role()
                if rec.target_slot_id.role_id != off_role:
                    raise ValidationError(_(
                        "The Target Shift on %s is not an Off-Day. "
                        "You can only submit an Off-Day Swap if the target shift is an Off shift."
                    ) % rec.target_date)

    def _apply_to_schedule(self):
        self.ensure_one()
        original_slot = self.original_shift_id[:1]
        if not original_slot:
            raise UserError(_("No planning slot found on the original date."))

        if self.request_type == "shift_swap":
            target_slot = self.target_slot_id[:1]
            if not target_slot:
                raise UserError(
                    _("No target planning slot found for the shift swap.")
                )

            to_target = self._slot_values_on(original_slot, self.target_date)
            to_original = self._slot_values_on(target_slot, self.original_date)
            original_slot.sudo().write(to_original)
            target_slot.sudo().write(to_target)

        elif self.request_type == "off_day_swap":
            if not self.role_id:
                raise UserError(
                    _("No Off role found for the target date.")
                )

            to_target = self._slot_values_on(original_slot, self.target_date)
            original_slot.sudo().write(to_target)
        else:
            self._set_shift(original_slot, self.original_date, self.target_shift_id)

    def _set_shift(self, slot, date, template):
        """Rewrite `slot` so it follows `template` on `date`."""
        if not slot or not template:
            raise UserError(_("No planning slot or shift found for %s.") % date)

        date = fields.Date.to_date(date)
        tz = pytz.timezone(self.employee_id.tz or self.env.user.tz or "UTC")

        start_local = pytz.utc.localize(slot.start_datetime).astimezone(tz)
        end_local = pytz.utc.localize(slot.end_datetime).astimezone(tz)
        duration = end_local - start_local

        new_start = tz.localize(datetime.combine(date, start_local.time()))
        new_end = tz.normalize(new_start + duration)

        slot.sudo().write({
            "role_id": template.role_id.id,
            "start_datetime": new_start.astimezone(pytz.UTC).replace(tzinfo=None),
            "end_datetime": new_end.astimezone(pytz.UTC).replace(tzinfo=None),
        })

    def _slot_values_on(self, slot, date):
        """Values to make a slot copy `slot`'s role and local times on `date`."""
        tz = pytz.timezone(self.employee_id.tz or self.env.user.tz or "UTC")
        start_local = pytz.utc.localize(slot.start_datetime).astimezone(tz)
        end_local = pytz.utc.localize(slot.end_datetime).astimezone(tz)
        shift = timedelta(days=(date - start_local.date()).days)

        new_start = tz.localize(start_local.replace(tzinfo=None) + shift)
        new_end = tz.localize(end_local.replace(tzinfo=None) + shift)
        return {
            "role_id": slot.role_id.id,
            "start_datetime": new_start.astimezone(pytz.UTC).replace(tzinfo=None),
            "end_datetime": new_end.astimezone(pytz.UTC).replace(tzinfo=None),
        }

    def _refresh_attendance_metrics(self):
        """Recompute attendance data for the dates touched by this request."""
        self.ensure_one()
        employee = self.employee_id
        tz = pytz.timezone(employee.tz or self.env.user.tz or "UTC")

        attendances = self.env["hr.attendance"].sudo()
        for d in {self.original_date, self.target_date}:
            day_start = tz.localize(datetime.combine(d, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
            day_end = tz.localize(datetime.combine(d, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
            attendances |= attendances.search([
                ("employee_id", "=", employee.id),
                ("check_in", ">=", day_start),
                ("check_in", "<=", day_end),
            ])

        if attendances and hasattr(attendances, "_update_overtime"):
            attendances._update_overtime()