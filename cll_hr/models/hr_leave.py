# -*- coding: utf-8 -*-

from odoo import api, Command, fields, models,_, tools
from odoo.exceptions import UserError, ValidationError


class HrLeave(models.Model):
    _inherit = "hr.leave"


    remark = fields.Text(string="Refused Reason")

    def activity_update(self):
        return


    def action_cancel_mobile(self):
        self.state = "cancel"

    def write(self, values):
        if 'state' in values and values['state'] == 'cancel':
            self = self.sudo()
        return super(HrLeave, self).write(values)

