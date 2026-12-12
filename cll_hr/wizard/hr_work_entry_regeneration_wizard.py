# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
from datetime import datetime

class HrWorkEntryRegenerationWizard(models.TransientModel):
    _inherit = 'hr.work.entry.regeneration.wizard'
    _description = 'Regenerate Employee Work Entries'

    date_from = fields.Date('From', required=True, default=lambda self: self._get_default_date_from())
    date_to = fields.Date('To', required=True, readonly=False, default=lambda self: self._get_default_date_to())

    def _get_payslip_period_config(self):
        """Get the configured start and end days from system parameters"""
        start_day = int(self.env['ir.config_parameter'].sudo().get_param('payroll.payslip_start_day', '26'))
        end_day = int(self.env['ir.config_parameter'].sudo().get_param('payroll.payslip_end_day', '25'))
        return start_day, end_day

    def _calculate_period_from_context_date(self, context_date):
        """
        Calculate the correct period based on context date
        If context date is 2026-06-30, returns (2026-05-26, 2026-06-25)
        """
        start_day, end_day = self._get_payslip_period_config()

        # Convert context date to date object
        if isinstance(context_date, str):
            context_date = fields.Date.to_date(context_date)

        # Calculate date_from: start_day of the month that contains the context date
        # But if context date day is less than start_day, use previous month
        date_from = context_date.replace(day=start_day)
        if context_date.day < start_day:
            # If context date is 2026-06-10 (day 10 < 26), then from should be 2026-05-26
            date_from = (context_date - relativedelta(months=1)).replace(day=start_day)

        # Calculate date_to: end_day of the month that contains the context date
        date_to = context_date.replace(day=end_day)

        # If date_to is before date_from, use next month for date_to
        if date_to < date_from:
            date_to = (date_to + relativedelta(months=1)).replace(day=end_day)

        return date_from, date_to

    def _get_default_payslip_period(self):
        """
        Calculate the default payslip period based on current date and configuration
        Returns: (date_from, date_to)
        Example: If today is 2026-06-08, returns (2026-05-26, 2026-06-25)
        """
        start_day, end_day = self._get_payslip_period_config()
        today = fields.Date.today()

        # Calculate date_from (start_day of previous month or current month)
        date_from = today.replace(day=start_day)

        # If current day is less than start_day, use previous month
        if today.day < start_day:
            date_from = (today - relativedelta(months=1)).replace(day=start_day)

        # If date_from is still in the future, go back one more month
        if date_from > today:
            date_from = (date_from - relativedelta(months=1)).replace(day=start_day)

        # Calculate date_to (end_day of current month or next month)
        date_to = today.replace(day=end_day)

        # If date_to is before date_from, move to next month
        if date_to < date_from:
            date_to = (date_to + relativedelta(months=1)).replace(day=end_day)

        return date_from, date_to

    def _get_default_date_from(self):
        """Get default from date - Priority: Config from context > Config > Context"""
        # FIRST PRIORITY: Calculate from config based on context date_end
        context_date_end = self.env.context.get('date_end')
        if context_date_end:
            date_from, _ = self._calculate_period_from_context_date(context_date_end)
            if date_from:
                return date_from

        # SECOND PRIORITY: Use directly from config calculation
        date_from, _ = self._get_default_payslip_period()
        if date_from:
            return date_from

        # THIRD PRIORITY: Use context date_start as fallback
        return self.env.context.get('date_start')

    def _get_default_date_to(self):
        """Get default to date - Priority: Config from context > Config > Context"""
        # FIRST PRIORITY: Calculate from config based on context date_end
        context_date_end = self.env.context.get('date_end')
        if context_date_end:
            _, date_to = self._calculate_period_from_context_date(context_date_end)
            if date_to:
                return date_to

        # SECOND PRIORITY: Use directly from config calculation
        _, date_to = self._get_default_payslip_period()
        if date_to:
            return date_to

        # THIRD PRIORITY: Use context date_end as fallback
        return self.env.context.get('date_end')

    @api.model
    def default_get(self, fields_list):
        """Override default_get to transform context dates to config period"""
        defaults = super(HrWorkEntryRegenerationWizard, self).default_get(fields_list)

        # Get context dates
        context_date_start = self.env.context.get('date_start')
        context_date_end = self.env.context.get('date_end')

        # If context has date_end, transform it to config period
        if context_date_end and ('date_from' in fields_list or 'date_to' in fields_list):
            start_day, end_day = self._get_payslip_period_config()

            # Convert context date to date object
            context_date = fields.Date.to_date(context_date_end)

            # Calculate date_from: ALWAYS use start_day of PREVIOUS month
            # Because period is previous month 26 to current month 25
            # Example: context_date = 2026-06-30 -> date_from should be 2026-05-26
            date_from = (context_date - relativedelta(months=1)).replace(day=start_day)

            # Calculate date_to: use end_day of CURRENT month
            # Example: context_date = 2026-06-30 -> date_to should be 2026-06-25
            date_to = context_date.replace(day=end_day)

            # Special case: If context_date day is less than end_day, we still want the same logic
            # Because the period is ALWAYS previous month start_day to current month end_day
            # No need to adjust further

            # Override defaults with calculated config dates
            if 'date_from' in fields_list:
                defaults['date_from'] = date_from
            if 'date_to' in fields_list:
                defaults['date_to'] = date_to

        return defaults
