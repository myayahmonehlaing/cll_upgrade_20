"""This module extends the res.config.settings model to include a new field
for configuring the maximum number of attendance records to fetch from the biometric device.
The field is stored as a configuration parameter, allowing it to be easily
accessed and modified through the Odoo settings interface."""

# pylint:disable=too-few-public-methods,import-error
from odoo import models, fields


class ResConfigSetting(models.TransientModel):
    """Inherit the model to add fields"""

    _inherit = "res.config.settings"

    maximum_record = fields.Integer(
        config_parameter="cll_zkt_attendance.maximum_record",
        help="Maximum number of records to fetch from the biometric device",
        string="Maximum Zkt Attendance Records",
    )
