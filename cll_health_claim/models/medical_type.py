from odoo import fields, models


class MedicleType(models.Model):
    _name = "health.claim.medical.type"
    _description = "Health Claim Medical Type"
    _check_company_auto = True

    name = fields.Char(string="Description", required=True)
    product_id = fields.Many2one(
        "product.product",
        domain=[("can_be_expensed", "=", True)],
        string="Medical Type",
        check_company=True,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )
