# models/charm_oauth_token.py
import logging
from datetime import datetime, timedelta

import requests
from odoo import _, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CharmOAuthToken(models.Model):
    _name = "charm.oauth.token"
    _description = "CharmHealth OAuth Token"
    _rec_name = "client_id"

    client_id = fields.Char(string="Client ID", required=True)
    client_secret = fields.Char(string="Client Secret", required=True)
    refresh_token = fields.Text(string="Refresh Token", required=True)
    access_token = fields.Text(string="Access Token")
    token_type = fields.Char(string="Token Type", default="Bearer")
    expires_in = fields.Integer(string="Expires In (seconds)")
    expires_at = fields.Datetime(string="Expires At")
    scope = fields.Text(string="Scope", help="OAuth scope permissions")
    notes = fields.Text(string="Notes")

    # API Configuration
    token_url = fields.Char(
        string="Token URL",
        default="https://accounts106.charmtracker.com/oauth/v2/token",
        required=True,
    )
    redirect_uri = fields.Char(
        string="Redirect URI",
        default="https://sandbox3.charmtracker.com/ehr/physician/mySpace.do?ACTION=SHOW_OAUTH_JSON",
        required=True,
    )

    is_active = fields.Boolean(string="Is Active", default=True)
    last_refresh_date = fields.Datetime(string="Last Refresh Date")
    refresh_count = fields.Integer(string="Refresh Count", default=0)

    def refresh_access_token(self):
        """
        Refresh the access token using the refresh token
        """
        self.ensure_one()

        try:
            # Prepare request parameters
            params = {
                "refresh_token": self.refresh_token,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "redirect_uri": self.redirect_uri,
                "grant_type": "refresh_token",
            }

            _logger.info("Refreshing access token for client: {%s}", self.client_id)

            # Make the token refresh request
            response = requests.post(self.token_url, params=params, timeout=30)

            if response.status_code == 200:
                data = response.json()

                # Update token data with response
                self.write(
                    {
                        "access_token": data.get("access_token"),
                        "token_type": data.get("token_type", "Bearer"),
                        "expires_in": data.get("expires_in", 3600),
                        "scope": data.get("scope", ""),
                        "expires_at": datetime.now()
                        + timedelta(seconds=data.get("expires_in", 3600)),
                        "last_refresh_date": fields.Datetime.now(),
                        "refresh_count": self.refresh_count + 1,
                        "is_active": True,
                    }
                )

                _logger.info(
                    "Access token refreshed successfully for client: {%s}",
                    self.client_id,
                )
                return True

            error_msg = (
                "Failed to refresh token: {%s} - {%s}",
                (response.status_code, response.text),
            )
            _logger.error(error_msg)
            self.write({"is_active": False, "notes": error_msg})
            return False

        except requests.exceptions.Timeout:
            error_msg = "Token refresh request timed out"
            _logger.error(error_msg)
            self.write({"is_active": False, "notes": error_msg})
            return False

    def get_valid_access_token(self):
        """
        Get a valid access token, refreshing if expired
        """
        self.ensure_one()

        # Check if token is expired or about to expire (within 5 minutes)
        if self.expires_at and self.expires_at <= datetime.now() + timedelta(minutes=5):
            _logger.info("Access token is expired or about to expire, refreshing...")
            success = self.refresh_access_token()
            if not success:
                raise ValidationError(
                    _(
                        "Failed to refresh access token. Please check OAuth configuration."
                    )
                )

        # If token is still not valid after refresh, raise error
        if not self.is_active or not self.access_token:
            raise ValidationError(
                _("No valid access token available. Please check OAuth configuration.")
            )

        return self.access_token

    def get_authorization_header(self):
        """
        Get the authorization header for API calls
        """
        self.ensure_one()
        token = self.get_valid_access_token()
        return f"{self.token_type} {token}"

    def test_connection(self):
        """
        Test the OAuth connection by refreshing token
        """
        self.ensure_one()

        try:
            success = self.refresh_access_token()
            if success:
                _logger.info(
                    "Test connection successful. Token valid until: {%s}",
                    (self.expires_at),
                )
                return {
                    "status": "success",
                    "message": f"Token valid until: {self.expires_at}",
                    "scope": self.scope,
                    "expires_in": self.expires_in,
                }
            return {
                "status": "error",
                "message": "Failed to refresh token. Please check credentials.",
            }
        except (requests.ConnectionError, requests.ConnectTimeout) as e:
            return {"status": "error", "message": str(e)}

    def get_token_info(self):
        """
        Get detailed token information
        """
        self.ensure_one()

        return {
            "client_id": self.client_id,
            "token_type": self.token_type,
            "expires_in": self.expires_in,
            "expires_at": (
                self.expires_at.strftime("%Y-%m-%d %H:%M:%S")
                if self.expires_at
                else None
            ),
            "is_expired": self.expires_at and self.expires_at <= datetime.now(),
            "is_active": self.is_active,
            "scope": self.scope,
            "last_refresh_date": (
                self.last_refresh_date.strftime("%Y-%m-%d %H:%M:%S")
                if self.last_refresh_date
                else None
            ),
            "refresh_count": self.refresh_count,
        }

    def refresh_all_tokens(self):
        """
        Refresh all active tokens (called by cron)
        """
        tokens = self.search([("is_active", "=", True)])
        success_count = 0

        for token in tokens:
            try:
                if token.refresh_access_token():
                    success_count += 1
                else:
                    _logger.error(
                        "Failed to refresh token for client: {%s}", (token.client_id)
                    )
            except (requests.ConnectionError, requests.ConnectTimeout) as e:
                _logger.error(
                    "Error refreshing token for client %s: %s", token.client_id, str(e)
                )

        if tokens:
            _logger.info("Refreshed %s/%s tokens", success_count, len(tokens))
        return success_count

    def cleanup_expired_tokens(self):
        """
        Cleanup expired or inactive tokens
        """
        expired = self.search(
            [
                "|",
                ("is_active", "=", False),
                ("expires_at", "<=", datetime.now() - timedelta(days=7)),
            ]
        )
        count = len(expired)
        expired.unlink()
        _logger.info("Cleaned up {%s} expired tokens", count)
        return count
