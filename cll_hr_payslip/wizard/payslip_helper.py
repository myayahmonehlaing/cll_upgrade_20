COLUMN_MAPPING = {
    "NBO": "amount",
    "BASIC": "amount",
    "TBS": "amount",
    "DA": "amount",
    "EXD": "amount",
    "TDA": "amount",
    "PCF": "amount",
    # "NBO_DAY": "days_or_hours",
    "TSP": "amount",
    # "BT": "amount",
    # "YSI": "amount",
    "NAB": "amount",
    "NLB1": "amount",
    "OA": "amount",
    # "LEAVE120": "days_or_hours",
    # "DADEDUCT": "amount",
    "ABSENT90": "days_or_hours",
    "ABSENT": "amount",
    "LEAVE90": "days_or_hours",
    "UNPAID": "amount",
    "OVERTIMEPAY_DAY": "days_or_hours",
    "OVERTIMEPAY": "amount",
    # Add more mappings as needed based on your codes
    "PF": "amount",
    "HF": "amount",
    "SEA": "amount",
    "OI": "amount",
    "FD": "amount",
    "OD": "amount",
    "OUT_DAY": "days_or_hours",
    "OUT": "amount",
    "SAA": "amount",
    "SAD": "amount",
    "NPIT": "amount",
    "SSB": "amount",
    "PIT": "amount",
    "SEF": "amount",
    "UDE": "amount",
    "HOF": "amount",
    "NTI": "amount",
    "NTD": "amount",
    "NET": "amount",
}

COLUMNS = [
    ("No", 5, "no", "no"),
    ("Batch", 15, "char", "char"),
    ("Period", 15, "char", "char"),
    ("Employee ID", 18, "char", "char"),
    ("Employee Name", 20, "char", "char"),
    ("Job Grade", 15, "char", "char"),
    ("Designation", 20, "char", "char"),
    ("Department", 15, "char", "char"),
    ("Join Date", 15, "date", "char"),
    ("Working Life(Service Years)", 30, "char", "char"),
    ("Gender", 10, "char", "char"),
    ("Bank Account", 20, "char", "char"),
    ("NRC Number", 20, "char", "char"),
    ("Entity", 8, "char", "char"),
    # ("Contract Type", 15, "char", "char"),
    ("Basic OT Hours", 20, "float", "float"),
    ("Basic OT Amount", 20, "number", "number"),
    ("Basic Salary", 18, "number", "number"),
    ("Total Basic Salary", 20, "number", "number"),
    ("Daily Allowance", 20, "number", "number"),
    ("Extra DA", 20, "number", "number"),
    ("Total Daily Allowance", 25, "number", "number"),
    ("Proficiency Fees", 20, "number", "number"),
    ("Total Salary Package", 25, "number", "number"),
    # ("Yearly Salary Increase", 30, "number", "number"),
    ("Non Absent Bonus", 23, "number", "number"),
    ("Non Late Bonus", 20, "number", "number"),
    ("Other Allowances", 20, "number", "number"),
    # ("Paid Leave Days", 20, "float", "float"),
    # ("Paid Leave Deduction", 25, "number", "number"),
    ("Absent Days", 15, "float", "float"),
    ("Absent Deduction", 23, "number", "number"),
    ("Unpaid Leave Days", 23, "float", "float"),
    ("Unpaid Leave Deduction", 25, "number", "number"),
    ("Total OT Hrs", 20, "float", "float"),
    ("OT Amount", 15, "number", "number"),
    ("Productivity Fees", 20, "number", "number"),
    ("Home Service Fees", 20, "number", "number"),
    ("Special Allowance", 23, "number", "number"),
    # ("No Off Day Allowance", 23, "number", "number"),
    ("Other Income", 23, "number", "number"),
    # ("Late Deduction", 23, "number", "number"),
    ("Fine Deduction", 23, "number", "number"),
    ("Other Deduction", 23, "number", "number"),
    ("Pay Cycle Deduction Days", 30, "float", "float"),
    ("Pay Cycle Deduction Amount", 30, "number", "number"),
    ("Salary Adj Allowance", 28, "number", "number"),
    ("Salary Adj Deduction", 28, "number", "number"),
    # ('Not Calculated Days', 30, "float", "float"),
    # ('Not Calculated Amount', 30, "number", "number"),
    ("Gross Salary", 20, "number", "number"),
    ("SSB", 10, "number", "number"),
    ("PIT", 10, "number", "number"),
    ("SEF", 10, "number", "number"),
    ("Uniform Deposit", 20, "number", "number"),
    ("Hostel Fees", 23, "number", "number"),
    ("Non-Tax Income", 23, "number", "number"),
    ("Non-Tax Deduction", 23, "number", "number"),
    ("Net Salary", 18, "number", "number")
]

SLIP_QUERY = """
SELECT slip.id, batch.name AS batch_name, CONCAT(TO_CHAR(slip.date_from, 'YYYY-MM-DD'), ' - ', TO_CHAR(slip.date_to, 'YYYY-MM-DD')) AS period, emp.x_studio_fingerprint_id, emp.name, grade.x_name, job.name ->> 'en_US',
department.name ->> 'en_US', emp.x_studio_joined_date,
CASE
    WHEN version.contract_date_start IS NOT NULL THEN
    CONCAT(EXTRACT(YEAR FROM AGE(CURRENT_DATE, version.contract_date_start)), ' years, ',
            EXTRACT(MONTH FROM AGE(CURRENT_DATE, version.contract_date_start)), ' months, ',
            EXTRACT(DAY FROM AGE(CURRENT_DATE, version.contract_date_start)), ' days')
    ELSE '0 years, 0 months, 0 days'
END AS service_duration,
INITCAP(version.sex), 
(
    SELECT STRING_AGG(
        bank.account_number,
        ', '
        ORDER BY bank.account_number
    )
    FROM employee_bank_account_rel AS emp_bank_rel
    JOIN res_partner_bank AS bank
        ON bank.id = emp_bank_rel.bank_account_id
    WHERE emp_bank_rel.employee_id = emp.id
) AS bank_accounts,
version.identification_id, company.name AS company_name, slip.overtime_hours AS basic_ot_hours
FROM hr_payslip AS slip
LEFT JOIN hr_employee AS emp ON emp.id = slip.employee_id
JOIN hr_payslip_run AS batch ON batch.id = slip.payslip_run_id
JOIN res_company AS company ON company.id = emp.company_id
LEFT JOIN x_job_grade_code AS grade ON grade.id = emp.x_studio_job_grade_code
LEFT JOIN hr_version AS version ON version.id = emp.current_version_id
LEFT JOIN hr_job AS job ON job.id = version.job_id
LEFT JOIN hr_department AS department ON department.id = version.department_id
WHERE %s AND %s AND %s AND %s AND %s
ORDER BY emp.id, slip.id
"""

LINE_QUERY = """
SELECT code, total
FROM hr_payslip_line
WHERE slip_id = %s
"""

ENTRY_QUERY = """
SELECT entry_type.code , work_days.number_of_days, work_days.number_of_hours, work_days.amount
FROM hr_payslip_worked_days AS work_days
JOIN hr_work_entry_type AS entry_type ON entry_type.id= work_days.work_entry_type_id
WHERE payslip_id = %s
"""


@staticmethod
def add_workbook_format(workbook): #pylint: disable= too-many-statements
    """Add workbook format"""
    colors = {
        "white_orange": "#FFFFDB",
        "orange": "#FFC300",
        "red": "#FF0000",
        "yellow": "#F6FA03",
    }

    wbf = {}
    wbf["header"] = workbook.add_format(
        {
            "bold": 1,
            "align": "center",
            "bg_color": "#FFFFDB",
            "font_color": "#000000",
            "font_name": "Georgia",
        }
    )
    wbf["header"].set_border()

    wbf["header_orange"] = workbook.add_format(
        {
            "bold": 1,
            "align": "center",
            "bg_color": colors["orange"],
            "font_color": "#000000",
            "font_name": "Georgia",
        }
    )
    wbf["header_orange"].set_border()

    wbf["header_yellow"] = workbook.add_format(
        {
            "bold": 1,
            "align": "center",
            "bg_color": colors["yellow"],
            "font_color": "#000000",
            "font_name": "Georgia",
        }
    )
    wbf["header_yellow"].set_border()

    wbf["header_no"] = workbook.add_format(
        {
            "bold": 1,
            "align": "center",
            "bg_color": "#FFFFDB",
            "font_color": "#000000",
            "font_name": "Georgia",
        }
    )
    wbf["header_no"].set_border()
    wbf["header_no"].set_align("vcenter")

    wbf["footer"] = workbook.add_format({"align": "left", "font_name": "Georgia"})

    wbf["content_datetime"] = workbook.add_format(
        {"num_format": "yyyy-mm-dd hh:mm:ss", "font_name": "Georgia"}
    )
    wbf["content_datetime"].set_left()
    wbf["content_datetime"].set_right()

    wbf["content_date"] = workbook.add_format(
        {"num_format": "yyyy-mm-dd", "font_name": "Georgia"}
    )
    wbf["content_date"].set_left()
    wbf["content_date"].set_right()

    wbf["title_doc"] = workbook.add_format(
        {
            "bold": True,
            "align": "center",
            "valign": "vcenter",
            "font_size": 20,
            "font_name": "Georgia",
        }
    )

    wbf["company"] = workbook.add_format({"align": "left", "font_name": "Georgia"})
    wbf["company"].set_font_size(11)

    wbf["content"] = workbook.add_format()
    wbf["content"].set_left()
    wbf["content"].set_right()

    wbf["content_float"] = workbook.add_format(
        {"align": "right", "num_format": "#,##0.00", "font_name": "Georgia"}
    )
    wbf["content_float"].set_right()
    wbf["content_float"].set_left()

    wbf["content_number"] = workbook.add_format(
        {"align": "right", "num_format": "#,##0", "font_name": "Georgia"}
    )
    wbf["content_number"].set_right()
    wbf["content_number"].set_left()

    wbf["content_percent"] = workbook.add_format(
        {"align": "right", "num_format": "0.00%", "font_name": "Georgia"}
    )
    wbf["content_percent"].set_right()
    wbf["content_percent"].set_left()

    wbf["total_float"] = workbook.add_format(
        {
            "bold": 1,
            "bg_color": colors["white_orange"],
            "align": "right",
            "num_format": "#,##0.00",
            "font_name": "Georgia",
        }
    )
    wbf["total_float"].set_top()
    wbf["total_float"].set_bottom()
    wbf["total_float"].set_left()
    wbf["total_float"].set_right()

    wbf["total_number"] = workbook.add_format(
        {
            "align": "right",
            "bg_color": colors["white_orange"],
            "bold": 1,
            "num_format": "#,##0",
            "font_name": "Georgia",
        }
    )
    wbf["total_number"].set_top()
    wbf["total_number"].set_bottom()
    wbf["total_number"].set_left()
    wbf["total_number"].set_right()

    wbf["total"] = workbook.add_format(
        {
            "bold": 1,
            "bg_color": colors["white_orange"],
            "align": "center",
            "font_name": "Georgia",
        }
    )
    wbf["total"].set_left()
    wbf["total"].set_right()
    wbf["total"].set_top()
    wbf["total"].set_bottom()

    wbf["total_float_yellow"] = workbook.add_format(
        {
            "bold": 1,
            "bg_color": colors["yellow"],
            "align": "right",
            "num_format": "#,##0.00",
            "font_name": "Georgia",
        }
    )
    wbf["total_float_yellow"].set_top()
    wbf["total_float_yellow"].set_bottom()
    wbf["total_float_yellow"].set_left()
    wbf["total_float_yellow"].set_right()

    wbf["total_number_yellow"] = workbook.add_format(
        {
            "align": "right",
            "bg_color": colors["yellow"],
            "bold": 1,
            "num_format": "#,##0",
            "font_name": "Georgia",
        }
    )
    wbf["total_number_yellow"].set_top()
    wbf["total_number_yellow"].set_bottom()
    wbf["total_number_yellow"].set_left()
    wbf["total_number_yellow"].set_right()

    wbf["total_yellow"] = workbook.add_format(
        {
            "bold": 1,
            "bg_color": colors["yellow"],
            "align": "center",
            "font_name": "Georgia",
        }
    )
    wbf["total_yellow"].set_left()
    wbf["total_yellow"].set_right()
    wbf["total_yellow"].set_top()
    wbf["total_yellow"].set_bottom()

    wbf["total_float_orange"] = workbook.add_format(
        {
            "bold": 1,
            "bg_color": colors["orange"],
            "align": "right",
            "num_format": "#,##0.00",
            "font_name": "Georgia",
        }
    )
    wbf["total_float_orange"].set_top()
    wbf["total_float_orange"].set_bottom()
    wbf["total_float_orange"].set_left()
    wbf["total_float_orange"].set_right()

    wbf["total_number_orange"] = workbook.add_format(
        {
            "align": "right",
            "bg_color": colors["orange"],
            "bold": 1,
            "num_format": "#,##0",
            "font_name": "Georgia",
        }
    )
    wbf["total_number_orange"].set_top()
    wbf["total_number_orange"].set_bottom()
    wbf["total_number_orange"].set_left()
    wbf["total_number_orange"].set_right()

    wbf["total_orange"] = workbook.add_format(
        {
            "bold": 1,
            "bg_color": colors["orange"],
            "align": "center",
            "font_name": "Georgia",
        }
    )
    wbf["total_orange"].set_left()
    wbf["total_orange"].set_right()
    wbf["total_orange"].set_top()
    wbf["total_orange"].set_bottom()

    wbf["header_detail_space"] = workbook.add_format({"font_name": "Georgia"})
    wbf["header_detail_space"].set_left()
    wbf["header_detail_space"].set_right()
    wbf["header_detail_space"].set_top()
    wbf["header_detail_space"].set_bottom()

    wbf["header_detail"] = workbook.add_format(
        {"bg_color": "#E0FFC2", "font_name": "Georgia"}
    )
    wbf["header_detail"].set_left()
    wbf["header_detail"].set_right()
    wbf["header_detail"].set_top()
    wbf["header_detail"].set_bottom()

    return wbf, workbook
