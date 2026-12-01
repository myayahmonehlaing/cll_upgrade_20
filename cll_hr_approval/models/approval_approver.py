# -*- coding: utf-8 -*-
from odoo import models


class ApprovalApproverApprover(models.Model):
    """
    Model representing approvers for approval.approver with status tracking
    and activity scheduling for approval workflow.
    """

    _inherit = "approval.approver.approver"

    def get_activity_status(self):
        states = super().get_activity_status()
        return states + ["confirm"]


    def get_approve_status(self):
        states = super().get_approve_status()
        return states + ["validate1"]

