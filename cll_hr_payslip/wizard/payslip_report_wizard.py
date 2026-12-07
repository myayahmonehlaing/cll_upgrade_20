#-*- coding: utf-8 -*-
#pylint: disable= consider-using-f-string, too-many-locals, too-many-branches, too-many-statements
import base64
from datetime import datetime
from io import BytesIO

import xlsxwriter
from odoo import api, fields, models
from odoo.tools.binary import BinaryBytes

from .payslip_helper import (
    COLUMN_MAPPING,
    COLUMNS,
    ENTRY_QUERY,
    LINE_QUERY,
    SLIP_QUERY,
    add_workbook_format,
)


class PayslipReportWizard(models.TransientModel):
    _name = "payslip.report.wizard"
    _description = "Payslip Report .xlsx"

    @api.model
    def get_default_date_tz(self):
        """Get default date by user timezone"""
        return fields.Datetime.context_timestamp(self, datetime.now())

    datas = fields.Binary("File", readonly=True)
    datas_fname = fields.Char("Filename", readonly=True)
    employee_ids = fields.Many2many(
        "hr.employee",
        "payslip_employee_rel",
        "payslip_report_id",
        "employee_id",
        "Employees",
    )
    department_ids = fields.Many2many(
        "hr.department",
        "payslip_department_rel",
        "payslip_report_id",
        "department_id",
        "Departments",
    )
    from_date = fields.Date()
    to_date = fields.Date()

    company_id = fields.Many2one(
        comodel_name="res.company",
        default=lambda self: self.env.company,
        domain=lambda self: ([("id", "in", self.env.companies.ids)]),
    )

    def _get_worklines_payslines(self, payslip_data):
        line_data = {key: {"days_or_hours": 0, "amount": 0} for key in COLUMN_MAPPING}

        payslip_id = payslip_data[0]
        payslip_data = list(payslip_data[1:])
        # Fetch related payslip lines using the payslip ID
        self.env.cr.execute(LINE_QUERY, (payslip_id,))
        payslip_lines = self.env.cr.fetchall()

        # Map the fetched payslip lines to the dictionary based on the 'code'
        for line in payslip_lines:
            code = line[0]
            total = line[1]
            if code in COLUMN_MAPPING:
                value_type = COLUMN_MAPPING.get(code, "days_or_hours")
                if line_data[code][value_type]:
                    line_data[code][value_type] += total
                else:
                    line_data[code][value_type] = total

        # Fetch related worked days using the payslip ID
        self.env.cr.execute(ENTRY_QUERY, (payslip_id,))
        worked_days = self.env.cr.fetchall()

        # Update line_data with worked days data
        for work_day in worked_days:
            code, number_of_days, number_of_hours, _ = work_day
            if code in line_data:
                if code == "NOTCAL100":
                    line_data[code]["days_or_hours"] = number_of_days
                elif code == "OVERTIMEPAY":
                    line_data[code]["days_or_hours"] = number_of_hours
                elif code == "OUT":
                    line_data[code]["days_or_hours"] = number_of_days
                value_type = COLUMN_MAPPING.get(code, "days_or_hours")
                if value_type == "days_or_hours":
                    line_data[code]["days_or_hours"] = number_of_days

        # Generate row_data by combining payslip data and line_data
        for code, data_type in COLUMN_MAPPING.items():
            actual_code = code.split("_")[0] if "_" in code else code
            #
            # Get the value based on the type specified in the mapping
            value = None
            if isinstance(line_data.get(actual_code), dict):
                value = line_data[actual_code].get(data_type, 0)
            else:
                value = line_data.get(actual_code, 0)
            # Add the value to row_data
            payslip_data.append(value)
        return payslip_data

    def print_excel_report(self):
        """Generate Excel report for payslips based on selected criteria.

        Returns:
            action: action to download the generated Excel file.
        """
        data = self.read()[0]
        employee_ids = data.get("employee_ids")
        department_ids = data.get("department_ids")
        department_ids = data.get("department_ids")
        from_date = data.get("from_date")
        to_date = data.get("to_date")
        company_id = data.get("company_id")

        if employee_ids:
            employee_ids = self.env["hr.employee"].search([("id", "in", employee_ids)])
            employee_ids = [emp.id for emp in employee_ids]
        where_employee_ids = " 1=1 "
        if employee_ids:
            where_employee_ids = " slip.employee_id in %s" % str(
                tuple(employee_ids)
            ).replace(",)", ")")
        if department_ids:
            department_ids = self.env["hr.department"].search(
                [("id", "in", department_ids)]
            )
            department_ids = [department.id for department in department_ids]
        where_department_ids = " 1=1 "
        if department_ids:
            where_department_ids = " slip.department_id in %s" % str(
                tuple(department_ids)
            ).replace(",)", ")")
        where_from_date = " 1=1 "
        if from_date:
            where_from_date = " slip.date_from >= '%s'" % (from_date)
        where_to_date = " 1=1 "
        if to_date:
            where_to_date = " slip.date_to <= '%s'" % (to_date)
        where_company_id = " 1=1 "
        if company_id:
            where_company_id = " emp.company_id = '%s'" % (company_id[0])

        datetime_string = self.get_default_date_tz().strftime("%Y-%m-%d %H:%M:%S")
        date_string = self.get_default_date_tz().strftime("%Y-%m-%d")
        report_name = "Payslip Report"
        filename = "%s %s" % (report_name, date_string)

        datetime_format = "%Y-%m-%d %H:%M:%S"
        utc = datetime.now().strftime(datetime_format)
        utc = datetime.strptime(utc, datetime_format)
        tz = self.get_default_date_tz().strftime(datetime_format)
        tz = datetime.strptime(tz, datetime_format)
        duration = tz - utc
        hours = duration.seconds / 60 / 60
        if hours > 1 or hours < 1:
            hours = str(hours) + " hours"
        else:
            hours = str(hours) + " hour"

        self._cr.execute(
            SLIP_QUERY
            % (
                where_department_ids,
                where_employee_ids,
                where_from_date,
                where_to_date,
                where_company_id,
            )
        )
        payslips = self._cr.fetchall()

        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = add_workbook_format(workbook)

        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range("A2:N3", report_name, wbf["title_doc"])

        # worksheet.write(5, 0, "From:", wbf["header"])
        # worksheet.write(5, 1, str(from_date) if from_date else "All", wbf["content_date"])
        # worksheet.write(5, 2, "To:", wbf["header"])
        # worksheet.write(5, 3, str(to_date) if to_date else "All", wbf["content_date"])

        row = 5

        col = 0
        for column in COLUMNS:
            column_name = column[0]
            column_width = column[1]
            worksheet.set_column(col, col, column_width)
            worksheet.write(row - 1, col, column_name, wbf["header"])

            col += 1

        row += 1
        no = 1

        column_float_number = {}
        for payslip in payslips:
            payslip_data = self._get_worklines_payslines(payslip)

            col = 0
            for column in COLUMNS:
                column_type = column[2]
                col_value = payslip_data[col - 1] if col > 0 else None

                # Determine the write format based on the column type
                if column_type == "char":
                    col_value = col_value if col_value else ""
                    wbf_value = wbf["content"]
                elif column_type == "no":
                    col_value = no
                    wbf_value = wbf["content"]
                elif column_type == "datetime":
                    col_value = (
                        col_value.strftime("%Y-%m-%d %H:%M:%S") if col_value else ""
                    )
                    wbf_value = wbf["content"]
                elif column_type == "date":
                    col_value = col_value.strftime("%Y-%m-%d") if col_value else ""
                    wbf_value = wbf["content"]
                elif column_type == "float":
                    col_value = float(col_value) if col_value else 0.0
                    wbf_value = wbf["content_float"]
                else:  # Default to number type
                    col_value = col_value if col_value else 0
                    wbf_value = wbf["content_number"]

                # Accumulate float numbers for totals
                if column_type in ["float", "number"]:
                    column_float_number[col] = (
                        column_float_number.get(col, 0) + col_value
                    )

                # If col_value is a dictionary, extract its first value
                if isinstance(col_value, dict):
                    col_value = list(col_value.values())[0]
                worksheet.write(row - 1, col, col_value, wbf_value)

                col += 1

            row += 1
            no += 1

        worksheet.merge_range(
            "A%s:B%s" % (row, row), "Grand Total", wbf["total_orange"]
        )
        for x, column in enumerate(COLUMNS):
            if x in (0, 1):
                continue
            column_type = column[3]  # Use the column tuple directly
            if column_type == "char":
                worksheet.write(row - 1, x, "", wbf["total_orange"])
            else:
                if column_type == "float":
                    wbf_value = wbf["total_float_orange"]
                else:  # number
                    wbf_value = wbf["total_number_orange"]
                if x in column_float_number:
                    worksheet.write(row - 1, x, column_float_number[x], wbf_value)
                else:
                    worksheet.write(row - 1, x, 0, wbf_value)

        worksheet.write(
            "A%s" % (row + 2),
            "Date %s (%s)" % (datetime_string, self.env.user.tz or "UTC"),
            wbf["content_datetime"],
        )
        workbook.close()
        out = BinaryBytes(fp.getvalue())
        self.write({"datas": out, "datas_fname": filename})
        fp.close()
        filename += "%2Exlsx"

        return {
            "type": "ir.actions.act_url",
            "target": "new",
            "url": "web/content/?model="
            + self._name
            + "&id="
            + str(self.id)
            + "&field=datas&download=true&filename="
            + filename,
        }
