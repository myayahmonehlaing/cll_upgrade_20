# models/res_config_settings.py
# pylint: disable= broad-exception-caught

from odoo import _, api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # OAuth Configuration
    charm_oauth_client_id = fields.Char(
        string="Client ID",
        config_parameter="charm.oauth.client_id",
        help="OAuth Client ID from CharmHealth",
    )

    charm_oauth_client_secret = fields.Char(
        string="Client Secret",
        config_parameter="charm.oauth.client_secret",
        help="OAuth Client Secret from CharmHealth",
    )

    charm_oauth_refresh_token = fields.Char(
        string="Refresh Token",
        config_parameter="charm.oauth.refresh_token",
        help="OAuth Refresh Token from CharmHealth",
    )

    charm_oauth_token_url = fields.Char(
        string="Token URL",
        default="https://accounts106.charmtracker.com/oauth/v2/token",
        config_parameter="charm.oauth.token_url",
        help="OAuth Token URL",
    )

    charm_oauth_redirect_uri = fields.Char(
        string="Redirect URI",
        default="https://sandbox3.charmtracker.com/ehr/physician/mySpace.do?ACTION=SHOW_OAUTH_JSON",
        config_parameter="charm.oauth.redirect_uri",
        help="OAuth Redirect URI",
    )

    charm_base_url = fields.Char(
        string="API Base URL",
        default="https://ehr.charmtracker.com",
        config_parameter="charm.base.url",
        help="CharmHealth API Base URL",
    )

    charm_api_key = fields.Char(
        string="API Key",
        config_parameter="charm.api.key",
        help="CharmHealth API Key (fallback if OAuth not used)",
    )

    @api.model
    def get_values(self):
        """Get configuration values from ir.config_parameter"""
        res = super().get_values()
        # Get values from config parameters
        ir_config_sudo = self.env["ir.config_parameter"].sudo()
        res.update(
            {
                "charm_oauth_client_id": ir_config_sudo.get_str(
                    "charm.oauth.client_id", default=""
                ),
                "charm_oauth_client_secret": ir_config_sudo.get_str(
                    "charm.oauth.client_secret", default=""
                ),
                "charm_oauth_refresh_token": ir_config_sudo.get_str(
                    "charm.oauth.refresh_token", default=""
                ),
                "charm_oauth_token_url": ir_config_sudo.get_str(
                    "charm.oauth.token_url",
                    default="https://accounts106.charmtracker.com/oauth/v2/token",
                ),
                "charm_oauth_redirect_uri": ir_config_sudo.get_str(
                    "charm.oauth.redirect_uri",
                    default="https://sandbox3.charmtracker.com/ehr/physician/mySpace.do?ACTION=SHOW_OAUTH_JSON",
                ),
                "charm_base_url": ir_config_sudo.get_str(
                    "charm.base.url", default="https://ehr.charmtracker.com"
                ),
                "charm_api_key": ir_config_sudo.get_str("charm.api.key", default=""),
            }
        )
        return res

    @api.model
    def set_values(self):
        """Set configuration values to ir.config_parameter"""
        super().set_values()
        ir_config_sudo = self.env["ir.config_parameter"].sudo()
        ir_config_sudo.set_str(
            "charm.oauth.client_id", self.charm_oauth_client_id or ""
        )
        ir_config_sudo.set_str(
            "charm.oauth.client_secret", self.charm_oauth_client_secret or ""
        )
        ir_config_sudo.set_str(
            "charm.oauth.refresh_token", self.charm_oauth_refresh_token or ""
        )
        ir_config_sudo.set_str(
            "charm.oauth.token_url",
            self.charm_oauth_token_url
            or "https://accounts106.charmtracker.com/oauth/v2/token",
        )
        ir_config_sudo.set_str(
            "charm.oauth.redirect_uri",
            self.charm_oauth_redirect_uri
            or "https://sandbox3.charmtracker.com/ehr/physician/mySpace.do?ACTION=SHOW_OAUTH_JSON",
        )
        ir_config_sudo.set_str(
            "charm.base.url", self.charm_base_url or "https://ehr.charmtracker.com"
        )
        ir_config_sudo.set_str("charm.api.key", self.charm_api_key or "")

    def action_test_oauth_connection(self):
        """
        Test OAuth connection with current settings
        """
        try:
            # Test OAuth connection
            result = self._test_oauth_connection()

            if result.get("status") == "success":
                return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "title": _("Success"),
                        "message": result.get("message", "OAuth connection successful"),
                        "type": "success",
                        "sticky": False,
                    },
                }
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Error"),
                    "message": result.get("message", "OAuth connection failed"),
                    "type": "danger",
                    "sticky": True,
                },
            }

        except Exception as e:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Error"),
                    "message": str(e),
                    "type": "danger",
                    "sticky": True,
                },
            }

    def _test_oauth_connection(self):
        """Internal method to test OAuth connection"""
        try:
            # Get or create token record
            token = self.env["charm.oauth.token"].search(
                [("is_active", "=", True)], limit=1
            )

            if not token:
                # Check if we have credentials
                if not self.charm_oauth_client_id or not self.charm_oauth_refresh_token:
                    return {
                        "status": "error",
                        "message": "OAuth credentials not configured. Please fill in Client ID and Refresh Token.",
                    }

                # Create token record from settings
                token = self.env["charm.oauth.token"].create(
                    {
                        "client_id": self.charm_oauth_client_id,
                        "client_secret": self.charm_oauth_client_secret,
                        "refresh_token": self.charm_oauth_refresh_token,
                        "token_url": self.charm_oauth_token_url,
                        "redirect_uri": self.charm_oauth_redirect_uri,
                        "is_active": True,
                    }
                )

            # Test connection
            result = token.test_connection()
            return result

        except Exception as e:
            return {"status": "error", "message": str(e)}
