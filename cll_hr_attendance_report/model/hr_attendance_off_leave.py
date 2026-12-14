# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, tools
from types import SimpleNamespace

class AttendanceReportWizard(models.Model):
    _name = "hr.attendance.off.leave"
    _description = "Attendance Off Leave"
    _order = 'date, check_in ,employee_id'
    _auto = False

    figure_print_id = fields.Char("ID")
    employee_id = fields.Many2one("hr.employee", "Employee")
    job_id = fields.Many2one("hr.job", "Job Position")
    department_id = fields.Many2one("hr.department", "Department")
    company_id = fields.Many2one("res.company", "Company")
    date = fields.Date("Date")
    role_id = fields.Many2one("planning.role", "Shift Code")
    holiday_status_id = fields.Many2one("hr.work.entry.type", "Time Off Type")
    check_in = fields.Datetime(string="Check In", )
    check_out = fields.Datetime(string="Check Out",)
    worked_hours = fields.Float(string='Worked Hours',)
    late_check_in = fields.Integer("Late Minutes")
    early_check_in = fields.Integer("Early Check In")
    early_check_out = fields.Integer("Early Check Out")
    leave_start = fields.Datetime(string="Leave Start" )
    leave_end = fields.Datetime(string="Leave End")
    planning_start = fields.Datetime(string="Planning Start")
    planning_end = fields.Datetime(string="Planning End")
    schedule_start = fields.Datetime(string="Schedule Start")
    schedule_end = fields.Datetime(string="Schedule End")
    type =  fields.Selection(
        selection=[
            ('attendance', 'Attendance'),
            ('fullday-leave', 'Full Day Leave'),
            ('morning-leave', 'Morning Leave'),
            ('afternoon-leave', 'Afternoon Leave'),
            ('off', 'Off'),
            ('absent', 'Absent'),
        ],
        string='Status')

    def init(self):
        """Called automatically by Odoo on module install/upgrade."""
        self.init_results(self._get_default_filters())

    def _get_default_filters(self):
        """Build a simple namespace object with the filters init_results expects."""

        return SimpleNamespace(
            from_date="1900-01-01",
            to_date=fields.Date.context_today(self),
            employee_ids=False,
            department_ids=False,
            company_id=False,
        )

    def init_results(self, filters):
        date_from = filters.from_date or "1900-01-01"
        date_to = filters.to_date or fields.Date.context_today(self)
        first_params = [date_from, date_to]  # Use a list for easier extension
        second_params = []
        where_clause = []
        time_interval = "6 hours 30 minutes"

        if filters.employee_ids:
            where_clause.append('e.id IN %s')
            first_params.append(tuple(filters.employee_ids.ids or [0]))
            second_params.append(tuple(filters.employee_ids.ids or [0]))


        if filters.department_ids:
            where_clause.append('ep.department_id IN %s')
            first_params.append(tuple(filters.department_ids.ids or [0]))
            second_params.append(tuple(filters.department_ids.ids or [0]))



        if filters.company_id:
            where_clause.append('e.company_id = %s')
            first_params.append(filters.company_id.id)
            second_params.append(filters.company_id.id)



        where_clause_str = " AND ".join(where_clause)

        query_ = f"""
            WITH date_series AS (
                SELECT 
                    GENERATE_SERIES(
                        %s::DATE,  -- Start date
                        %s::DATE,  -- End date
                        '1 day'::INTERVAL
                    )::DATE AS date
            )
            SELECT 
                ROW_NUMBER() OVER () AS id, 
                figure_print_id,
                employee_id,
                job_id,
                department_id,
                company_id,
                date,
                COALESCE(role_id, NULL) AS role_id,  
                holiday_status_id,
                type,
                check_in,
                check_out,
                worked_hours,
                CASE 
                    WHEN EXTRACT(EPOCH FROM (check_in::TIMESTAMP - 
                          (CASE WHEN calendar_type = 'clinical' THEN planning_start::TIMESTAMP ELSE schedule_start::TIMESTAMP END))) / 60 >= 0 
                    THEN EXTRACT(EPOCH FROM (check_in::TIMESTAMP - 
                          (CASE WHEN calendar_type = 'clinical' THEN planning_start::TIMESTAMP ELSE schedule_start::TIMESTAMP END))) / 60  
                    ELSE 0                
                END AS late_check_in,
                CASE 
                    WHEN EXTRACT(EPOCH FROM (check_in::TIMESTAMP - 
                          (CASE WHEN calendar_type = 'clinical' THEN planning_start::TIMESTAMP ELSE schedule_start::TIMESTAMP END))) / 60 <= 0 
                    THEN -1 * EXTRACT(EPOCH FROM (check_in::TIMESTAMP - 
                          (CASE WHEN calendar_type = 'clinical' THEN planning_start::TIMESTAMP ELSE schedule_start::TIMESTAMP END))) / 60  
                    ELSE 0                
                END AS early_check_in,
                CASE 
                    WHEN EXTRACT(EPOCH FROM ((CASE WHEN calendar_type = 'clinical' THEN planning_end::TIMESTAMP ELSE schedule_end::TIMESTAMP END) - check_out::TIMESTAMP)) / 60 >= 0 
                    THEN EXTRACT(EPOCH FROM ((CASE WHEN calendar_type = 'clinical' THEN planning_end::TIMESTAMP ELSE schedule_end::TIMESTAMP END) - check_out::TIMESTAMP)) / 60  
                    ELSE 0                
                END AS early_check_out,      
                leave_start,
                leave_end,
                planning_start,
                planning_end,
                schedule_start,
                schedule_end
            FROM (
                SELECT                   
                    e.x_studio_fingerprint_id AS figure_print_id,
                    e.id AS employee_id,         
                    COALESCE(ep.job_id, NULL) AS job_id,   
                    COALESCE(ep.department_id, NULL) AS department_id,  
                    e.company_id,
                    d.date,
                    COALESCE(pr.id, NULL) AS role_id,   
                    CASE  
                        WHEN att.id IS NOT NULL THEN NULL
                        ELSE lv.work_entry_type_id
                    END AS holiday_status_id,
                    CASE 
                        WHEN att.id IS NOT NULL THEN 'attendance'
                        WHEN lv.work_entry_type_id IS NOT NULL AND request_duration in ('full','specific') THEN 'fullday-leave'                   
                        WHEN LOWER(TRIM(pr.name->>'en_US')) = 'off' THEN 'off'
                        WHEN lv.work_entry_type_id IS NULL AND pr.id IS NOT NULL AND e.calendar_type = 'clinical' THEN 'absent'
                        WHEN lv.work_entry_type_id IS NULL AND pr.id IS NULL AND e.calendar_type = 'clinical' THEN 'off'
                        WHEN rc_att_am.dayofweek in ('6','0') AND e.calendar_type = 'standard' THEN 'off'
                        WHEN lv.work_entry_type_id IS NULL AND pr.id IS NULL AND e.calendar_type = 'standard' THEN 'absent'
                        ELSE 'absent'
                    END AS type,
                    e.calendar_type,
                    att.check_in,
                    att.check_out,
                    att.worked_hours,    
                    CASE WHEN att.id IS NOT NULL THEN NULL ELSE lv.date_from END AS leave_start, 
                    CASE WHEN att.id IS NOT NULL THEN NULL ELSE lv.date_to END AS leave_end,
                    ps.start_datetime AS planning_start,
                    ps.end_datetime AS planning_end,
                    d.date + (rc_att_am.hour_from || ' hours')::INTERVAL - INTERVAL '{time_interval}' AS schedule_start,
                    d.date + (rc_att_pm.hour_to || ' hours')::INTERVAL - INTERVAL '{time_interval}' AS schedule_end
                FROM 
                    hr_employee e
                CROSS JOIN 
                    date_series d
                LEFT JOIN 
                   hr_employee_public ep
                   ON ep.employee_id = e.id 
                LEFT JOIN 
                    resource_calendar rc
                    ON rc.id = ep.resource_calendar_id
                LEFT JOIN 
                    resource_calendar_attendance rc_att_am
                    ON rc.id = rc_att_am.calendar_id 
                    AND rc_att_am.dayofweek::INTEGER = TO_CHAR(d.date, 'D')::INTEGER - 1 
                    AND rc_att_am.day_period = 'morning'
                LEFT JOIN 
                    resource_calendar_attendance rc_att_pm
                    ON rc.id = rc_att_pm.calendar_id 
                    AND rc_att_pm.dayofweek::INTEGER = TO_CHAR(d.date, 'D')::INTEGER - 1 
                    AND rc_att_pm.day_period = 'afternoon'
                LEFT JOIN 
                    hr_attendance att 
                    ON e.id = att.employee_id 
                    AND d.date = (att.check_in + INTERVAL '{time_interval}')::DATE
                LEFT JOIN 
                    hr_leave lv 
                    ON e.id = lv.employee_id 
                    AND d.date BETWEEN (lv.date_from + INTERVAL '{time_interval}')::DATE AND (lv.date_to + INTERVAL '{time_interval}')::DATE 
                    AND lv.state = 'validate' AND request_duration in ('full','specific')
                LEFT JOIN 
                    planning_slot_resource_resource_rel psr                 
                    ON psr.resource_resource_id = e.resource_id
                LEFT JOIN 
                    planning_slot ps 
                    ON ps.id = psr.planning_slot_id
                    AND d.date BETWEEN (ps.start_datetime + INTERVAL '{time_interval}')::DATE AND (ps.end_datetime + INTERVAL '{time_interval}')::DATE
                LEFT JOIN 
                    planning_role pr 
                    ON pr.id = ps.role_id
                {f"WHERE {where_clause_str}" if where_clause_str else ""}
                
                UNION ALL
                
                SELECT              
                    e.x_studio_fingerprint_id AS figure_print_id,
                    e.id AS employee_id,
                    COALESCE(ep.job_id, NULL) AS job_id,   
                    COALESCE(ep.department_id, NULL) AS department_id,    
                    e.company_id,       
                    lv.date_from::DATE AS date,
                    ps.role_id AS role_id,
                    lv.work_entry_type_id,
                    CASE  
                        WHEN request_date_from_period = 'am' THEN 'morning-leave'
                        ELSE 'afternoon-leave'
                    END AS type,
                    NULL AS calendar_type,
                    NULL AS check_in,
                    NULL AS check_out,
                    NULL AS worked_hours,                 
                    lv.date_from AS leave_start,
                    lv.date_to AS leave_end,
                    ps.start_datetime AS planning_start,
                    ps.end_datetime AS planning_end,
                    d.date + (rc_att_am.hour_from || ' hours')::INTERVAL - INTERVAL '{time_interval}' AS schedule_start,
                    d.date + (rc_att_pm.hour_to || ' hours')::INTERVAL - INTERVAL '{time_interval}' AS schedule_end
                FROM 
                    hr_employee e
                CROSS JOIN 
                    date_series d
                JOIN 
                   hr_employee_public ep
                   ON ep.employee_id = e.id 
                JOIN 
                    resource_calendar rc
                    ON rc.id = ep.resource_calendar_id
                JOIN 
                    resource_calendar_attendance rc_att_am
                    ON rc.id = rc_att_am.calendar_id 
                    AND rc_att_am.dayofweek::INTEGER = TO_CHAR(d.date, 'D')::INTEGER - 1 
                    AND rc_att_am.day_period = 'morning'
                JOIN 
                    resource_calendar_attendance rc_att_pm
                    ON rc.id = rc_att_pm.calendar_id 
                    AND rc_att_pm.dayofweek::INTEGER = TO_CHAR(d.date, 'D')::INTEGER - 1 
                    AND rc_att_pm.day_period = 'afternoon'                      
                JOIN 
                    hr_leave lv 
                    ON e.id = lv.employee_id 
                    AND d.date BETWEEN (lv.date_from + INTERVAL '{time_interval}')::DATE AND (lv.date_to + INTERVAL '{time_interval}')::DATE             
                    AND lv.request_duration in ('am','pm')
                    AND lv.state = 'validate'  
                    AND lv.work_entry_type_id IS NOT NULL
                LEFT JOIN 
                    planning_slot_resource_resource_rel psr                 
                    ON psr.resource_resource_id = e.resource_id
                LEFT JOIN 
                    planning_slot ps 
                    ON ps.id = psr.planning_slot_id
                    AND d.date BETWEEN (ps.start_datetime + INTERVAL '{time_interval}')::DATE AND (ps.end_datetime + INTERVAL '{time_interval}')::DATE
                LEFT JOIN 
                    planning_role pr 
                    ON pr.id = ps.role_id
                {f"WHERE {where_clause_str}" if where_clause_str else ""}
            ) AS combined_data

        """
        tools.drop_view_if_exists(self.env.cr, self._table)
        res = self.env.cr.execute(
            """CREATE OR REPLACE VIEW {} as ({})""".format(self._table, query_), first_params+ second_params)
        return res

