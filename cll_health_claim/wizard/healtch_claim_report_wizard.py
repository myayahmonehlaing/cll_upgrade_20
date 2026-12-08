# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.tools.safe_eval import safe_eval


class InventoryReportWizard(models.TransientModel):
    _name = "health.claim.usage.report.wizard"
    _description = "Inventory Report Wizard"

    company_id = fields.Many2many(
        comodel_name="res.company", string="Company", default=lambda self: self.env.companies)

    def _prepare_inventory_report(self):
        return {
            "company_id": self.company_id.ids
        }

    def button_view(self):
        vals = {}
        filters = self._prepare_inventory_report()
        report = self.sudo().create(filters)
        # init view data
        self.env["health.claim.usage.report"].init_results(report)
        action = self.env.ref("cll_health_claim.action_health_claim_usage_report").sudo()
        action['name'] = f"Usage Report"
        action['target'] = 'main'
        vals = action.read()[0]
        context = vals.get("context", {})
        if context:
            context = safe_eval(context)
        context["filters"] = filters
        vals["context"] = context
        return vals
