# models/charm_api_client.py
# pylint: disable= broad-exception-raised, broad-exception-caught

import logging

import requests
from odoo import _, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CharmAPIClient(models.Model):
    _name = "charm.api.client"
    _description = "CharmHealth API Client"
    _rec_name = "id"

    # Store the token as a computed field or use a helper
    def _get_oauth_token(self):
        """Get the active OAuth token record"""
        return self.env["charm.oauth.token"].search([("is_active", "=", True)], limit=1)

    def _get_authorization_header(self):
        """Get authorization header with valid token"""
        token = self._get_oauth_token()

        if not token:
            raise ValidationError(
                _(
                    "OAuth token not configured. Please set up OAuth credentials in settings."
                )
            )

        auth_header = token.get_authorization_header()
        return auth_header

    def _make_request(self, method, url, **kwargs):
        """
        Make an authenticated API request with automatic token refresh
        """
        max_retries = 2
        attempt = 0

        while attempt < max_retries:
            try:
                # Get valid token
                token = self._get_oauth_token()

                if not token:
                    raise ValidationError(
                        _(
                            "OAuth token not configured. Please set up OAuth credentials in settings."
                        )
                    )

                auth_header = token.get_authorization_header()

                # Prepare headers
                headers = kwargs.get("headers", {})
                headers["Authorization"] = auth_header
                headers["Content-Type"] = "application/json"
                headers["api_key"] = kwargs.pop("api_key")
                kwargs["headers"] = headers
                kwargs["timeout"] = kwargs.get("timeout", 30)  # Default timeout 30s
                # Make request
                response = requests.request(method, url, **kwargs)

                # If unauthorized and we have retries left, refresh token and retry
                if response.status_code == 401 and attempt < max_retries - 1:
                    if token:
                        token.refresh_access_token()
                    attempt += 1
                    continue

                return response

            except requests.exceptions.RequestException as e:
                _logger.error("Request error: {%s}", str(e))
                if attempt < max_retries - 1:
                    attempt += 1
                    continue
                raise

        raise Exception("Max retries exceeded")

    def get_invoice(self, invoice_id):
        """
        Fetch full invoice details with OAuth authentication
        """
        try:
            # Get configuration
            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )
            secret_key = config.get_str("charm.api.key", "")
            url = f"{base_url}/invoices/{invoice_id}"

            response = self._make_request("GET", url, api_key=secret_key, timeout=30)

            if response.status_code == 200:
                data = response.json()
                return data.get("invoice") or data.get("result") or data
            _logger.error("API error %s: %s", response.status_code, response.text)
            return None

        except Exception as e:
            _logger.error("Failed to fetch invoice %s: %s", invoice_id, str(e))
            return None

    def get_invoices(self, params=None):
        """
        Fetch invoices list with OAuth authentication
        """
        try:
            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )
            url = f"{base_url}/invoices"
            secret_key = config.get_str("charm.api.key", "")

            response = self._make_request("GET", url, params=params, api_key=secret_key, timeout=30)

            if response.status_code == 200:
                return response.json()
            _logger.error("API error %s: %s", response.status_code, response.text)
            return None

        except (
            requests.RequestException,
            requests.ConnectTimeout,
            requests.ConnectionError,
        ) as e:
            _logger.error("Failed to fetch invoices: %s", str(e))
            return None

    def get_patient_by_record_id(self, record_id):
        """
        Fetch patient details by record_id from CharmHealth API

        Args:
            record_id (str): Patient record ID (e.g., 'L000001', 'Win0099')
            facility_id (str): Facility ID (optional, defaults to 'ALL')

        Returns:
            dict: Patient data or None if not found
        """
        try:
            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )

            secret_key = config.get_str("charm.api.key", "")
            # Build URL for patients endpoint
            url = f"{base_url}/patients"

            # Prepare parameters
            params = {"facility_id": "ALL", "record_id": record_id}

            _logger.info("Fetching patient with record_id: %s", record_id)

            response = self._make_request(
                "GET", url, api_key=secret_key, params=params, timeout=30
            )

            if response.status_code == 200:
                data = response.json()

                if data.get("code") == "0" and data.get("patients"):
                    # Return the first patient match
                    patient = data["patients"][0]
                    _logger.info(
                        "Found patient: %s (ID: %s)",
                        patient.get("full_name"),
                        patient.get("patient_id"),
                    )
                    return patient

                _logger.warning("No patient found with record_id: %s", record_id)
                return None
            _logger.error("API error %s: %s", response.status_code, response.text)
            return None

        except (
            requests.RequestException,
            requests.ConnectTimeout,
            requests.ConnectionError,
        ) as e:
            _logger.error("Failed to fetch patient %s: %s", record_id, str(e))
            return None

    def get_patient_category_from_list(self, record_id):
        """
        Get patient category from CharmHealth using patient list API
        This uses the /patients endpoint which returns category as string

        Args:
            record_id (str): Patient record ID
            facility_id (str): Facility ID (optional)

        Returns:
            str: Category name or None
        """
        patient = self.get_patient_by_record_id(record_id)
        if patient:
            category = patient.get("category")
            _logger.info("Patient %s category: %s", record_id, category)
            return category
        return None

    def get_patient_category_by_id(self, patient_id, facility_id=None):
        """
        Get patient by ID and extract category

        Args:
            patient_id (str): Patient ID from CharmHealth
            facility_id (str): Facility ID (optional)

        Returns:
            str: Category name or None
        """
        try:
            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )

            # Use patient detail endpoint
            url = f"{base_url}/api/ehr/v1/patients/{patient_id}"

            params = {}
            if facility_id:
                params["facility_id"] = facility_id

            _logger.info("Fetching patient detail for ID: %s", patient_id)

            response = self._make_request("GET", url, params=params, timeout=30)

            if response.status_code == 200:
                data = response.json()

                if data.get("code") == "0" and data.get("patient"):
                    patient = data["patient"]
                    # Extract categories
                    categories = patient.get("categories", [])
                    if categories:
                        # You would need to fetch category names from categories API
                        # For now, return the first category ID
                        category_id = categories[0].get("category_id")
                        _logger.info(
                            "Patient %s has category ID: %s", patient_id, category_id
                        )
                        # Since we don't have category name, return None
                        # The list API already gives us the name
                        return None
                    return None
                _logger.warning("No patient found with ID: %s", patient_id)
                return None
            _logger.error("API error %s: %s", response.status_code, response.text)
            return None

        except Exception as e:
            _logger.error("Failed to fetch patient %s: %s", patient_id, str(e))
            return None

    def get_appointment_by_encounter_id(self, encounter_id, facility_id=None):
        """
        Fetch appointment details by encounter_id from CharmHealth API

        Args:
            encounter_id (str): Encounter ID from webhook
            facility_id (str): Facility ID (optional)

        Returns:
            dict: Appointment data or None if not found
        """
        try:
            if not encounter_id or encounter_id == "":
                _logger.info("No encounter_id provided, skipping appointment fetch")
                return None

            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )
            config = self.env["ir.config_parameter"].sudo()

            secret_key = config.get_str("charm.api.key", "")
            # Build URL for appointment endpoint
            # Use the appointment/encounter endpoint
            url = f"{base_url}/appointment/{encounter_id}"

            params = {}
            if facility_id:
                params["facility_id"] = facility_id

            _logger.info("Fetching appointment with encounter_id: %s", encounter_id)

            response = self._make_request(
                "GET", url, api_key=secret_key, params=params, timeout=30
            )

            if response.status_code == 200:
                data = response.json()

                if data.get("code") == "0" and data.get("output_string"):
                    appointment = data["output_string"]
                    return appointment
            _logger.error("API error %s: %s", response.status_code, response.text)
            return None

        except (
            requests.RequestException,
            requests.ConnectTimeout,
            requests.ConnectionError,
        ) as e:
            _logger.error(
                "Failed to fetch appointment for encounter_id %s: %s", encounter_id, str(e)
            )
            return None

    def get_appointment_by_id(self, appointment_id, facility_id=None):
        """
        Fetch appointment details by appointment_id

        Args:
            appointment_id (str): Appointment ID
            facility_id (str): Facility ID (optional)

        Returns:
            dict: Appointment data or None
        """
        try:
            if not appointment_id:
                return None

            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )

            secret_key = config.get_str("charm.api.key", "")

            url = f"{base_url}/appointment/{appointment_id}"

            params = {}
            if facility_id:
                params["facility_id"] = facility_id

            _logger.info("Fetching appointment with appointment_id: %s", appointment_id)

            response = self._make_request(
                "GET", url, api_key=secret_key, params=params, timeout=30
            )

            if response.status_code == 200:
                data = response.json()

                if data.get("code") == "0" and data.get("output_string"):
                    return data["output_string"]
            _logger.error("API error %s: %s", response.status_code, response.text)
            return None

        except Exception as e:
            _logger.error("Failed to fetch appointment %s: %s", appointment_id, str(e))
            return None

    def test_connection(self):
        """
        Test the API connection
        """
        try:
            # Get token and test request
            token = self._get_oauth_token()

            if not token:
                return {"status": "error", "message": "OAuth token not configured"}

            # Try to refresh token first
            if not token.refresh_access_token():
                return {
                    "status": "error",
                    "message": "Failed to refresh token. Please check credentials.",
                }

            # Make a test request
            config = self.env["ir.config_parameter"].sudo()
            base_url = config.get_str(
                "charm.base.url", "https://ehr.charmtracker.com"
            )

            response = self._make_request(
                "GET",
                f"{base_url}/api/ehr/v1/invoices",
                params={"start_index": 1, "count": 1},
                timeout=10,
            )

            if response.status_code == 200:
                return {
                    "status": "success",
                    "message": "Connection successful. Token valid.",
                    "token_info": token.get_token_info(),
                }
            return {
                "status": "error",
                "message": f"Connection failed: {response.status_code} - {response.text}",
            }

        except (
            ValidationError,
            requests.RequestException,
            requests.ConnectTimeout,
            requests.ConnectionError,
        ) as e:
            return {"status": "error", "message": str(e)}
