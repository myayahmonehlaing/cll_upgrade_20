from odoo import fields, models, api
from datetime import datetime
from random import choice
from string import digits
from dateutil.relativedelta import relativedelta


class VisitingProfessional(models.Model):
    _name = "hr.visiting.professional"
    _description = "Visiting Professional"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    @api.model
    def _lang_get(self):
        return self.env['res.lang'].get_installed()

    name = fields.Char(string="Name", required=True)
    visiting_professional_id = fields.Char(string="ID", readonly=True, copy=False, default="New", index=True)

    image_1920 = fields.Image(string="Photo")
    work_phone = fields.Char(string="Work Phone", tracking=True)
    work_email = fields.Char(string="Work Email", tracking=True)
    joined_date = fields.Date(string="Joined Date", tracking=True)
    id_card_issued_date = fields.Date(string="ID Card Issued Date", tracking=True)
    rfid_card_number = fields.Integer(string="RFID Card Number", tracking=True)
    active = fields.Boolean(string="Active", default=True)
    company_id = fields.Many2one('res.company')
    department_id = fields.Many2one('hr.department', 'Department')
    job_id = fields.Many2one('hr.job', 'Job Position')
    company_country_id = fields.Many2one('res.country', 'Company Country', related='company_id.country_id',
                                         readonly=True)
    company_country_code = fields.Char(related='company_country_id.code', depends=['company_country_id'], readonly=True)
    work_contact_id = fields.Many2one(
        'res.partner',
        string='Work Contact',
    )
    address_id = fields.Many2one(
        'res.partner',
        string='Work Address')
    employee_type = fields.Selection([
        ('employee', 'Employee'),
        ('student', 'Student'),
        ('trainee', 'Trainee'),
        ('contractor', 'Contractor'),
        ('freelance', 'Freelancer'),
    ], string='Employee Type', default='employee', required=True,
        help="The employee type. Although the primary purpose may seem to categorize employees, this field has also an impact in the Contract History. Only Employee type is supposed to be under contract and will have a Contract History.")
    pin = fields.Char(string="PIN", copy=False,
                      help="PIN used to Check In/Out in the Kiosk Mode of the Attendance application (if enabled in Configuration) and to change the cashier in the Point of Sale application.")
    barcode = fields.Char(string="Badge ID", help="ID used for employee identification.", copy=False)
    work_location_id = fields.Many2one('hr.work.location', 'Work Location', domain="[('address_id', '=', address_id)]")
    departure_reason_id = fields.Many2one("hr.departure.reason", string="Departure Reason",
                                          copy=False, tracking=True, ondelete='restrict')
    departure_description = fields.Html(string="Additional Information", copy=False)
    departure_date = fields.Date(string="Departure Date", copy=False, tracking=True)
    private_street = fields.Char(string="Private Street")
    private_street2 = fields.Char(string="Private Street2")
    private_city = fields.Char(string="Private City")
    private_state_id = fields.Many2one(
        "res.country.state", string="Private State",
        domain="[('country_id', '=?', private_country_id)]")
    private_zip = fields.Char(string="Private Zip")
    private_country_id = fields.Many2one("res.country", string="Private Country")
    private_phone = fields.Char(string="Private Phone")
    private_email = fields.Char(string="Private Email")
    private_car_plate = fields.Char(help="If you have more than one car, just separate the plates by a space.")
    country_id = fields.Many2one(
        'res.country', 'Nationality (Country)', tracking=True)
    lang = fields.Selection(selection=_lang_get, string="Lang")
    marital = fields.Selection(
        selection='_get_marital_status_selection',
        string='Marital Status',
        groups="hr.group_hr_user",
        default='single',
        tracking=True)
    spouse = fields.Boolean(string="Spouse Tax Pay")
    spouse_complete_name = fields.Char(string="Spouse Complete Name", tracking=True)
    spouse_birthdate = fields.Date(string="Spouse Birthdate", tracking=True)
    children = fields.Integer(string='Number of Dependent Children', tracking=True)
    children_under_18 = fields.Char(string="Children Under 18 Who Attending School or Collage")
    father_name = fields.Char(string="Father Name")
    place_of_birth = fields.Char('Place of Birth', tracking=True)
    country_of_birth = fields.Many2one('res.country', string="Country of Birth", tracking=True)
    birthday = fields.Date('Date of Birth', tracking=True)
    birthday_public_display = fields.Boolean('Show to all employees', groups="hr.group_hr_user", default=False)
    birthday_public_display_string = fields.Char("Public Date of Birth",
                                                 compute="_compute_birthday_public_display_string", default="hidden")
    ssnid = fields.Char('SSN No', help='Social Security Number', tracking=True)
    identification_id = fields.Char(string='Identification No', tracking=True)
    passport_id = fields.Char('Passport No', tracking=True)
    bank_account_no = fields.Char('Bank Account Number')
    permit_no = fields.Char('Work Permit No', tracking=True)
    visa_no = fields.Char('Visa No', tracking=True)
    visa_expire = fields.Date('Visa Expiration Date', tracking=True)
    work_permit_expiration_date = fields.Date('Work Permit Expiration Date', tracking=True)
    work_permit = fields.Char('Work Permit')
    certificate = fields.Selection([
        ('graduate', 'Graduate'),
        ('bachelor', 'Bachelor'),
        ('master', 'Master'),
        ('doctor', 'Doctor'),
        ('other', 'Other'),
    ], 'Certificate Level', default='other', tracking=True)
    study_field = fields.Char("Field of Study", tracking=True)
    study_school = fields.Char("School", tracking=True)
    emergency_contact = fields.Char("Emergency Contact Name", tracking=True)
    emergency_phone = fields.Char("Emergency Contact Phone", tracking=True)
    km_home_work = fields.Integer(string="Home-Work Distance", tracking=True)
    age = fields.Integer(string="Age", compute='_compute_age')
    is_non_resident = fields.Boolean(string='Non-resident', help='If recipient lives in a foreign country')

    contract_number = fields.Char(string="Employment Contract Number")
    race = fields.Char(string="Race")
    religion = fields.Char(string="Religion")
    blood_type = fields.Char(string="Blood Type")
    phd = fields.Char(string="PhD")
    master = fields.Char(string="Master")
    overseas_training = fields.Char(string="Overseas Training")
    degree = fields.Char(string="Degree")
    university = fields.Char(string="University Name")
    diploma = fields.Char(string="Diploma")
    certificates = fields.Char(string="Certificate")
    legal_name = fields.Char(compute='_compute_legal_name', store=True, readonly=False, groups="hr.group_hr_user")
    passport_expiration_date = fields.Date('Passport Expiration Date', groups="hr.group_hr_user", tracking=True)
    distance_home_work = fields.Integer(string="Home-Work Distance", groups="hr.group_hr_user", tracking=True)
    km_home_work = fields.Integer(string="Home-Work Distance in Km", groups="hr.group_hr_user",
                                  compute="_compute_km_home_work", inverse="_inverse_km_home_work", store=True,
                                  tracking=True)
    id_card = fields.Binary(string="ID Card Copy", groups="hr.group_hr_user")
    driving_license = fields.Binary(string="Driving License", groups="hr.group_hr_user")
    distance_home_work_unit = fields.Selection([
        ('kilometers', 'km'),
        ('miles', 'mi'),
    ], 'Home-Work Distance unit', groups="hr.group_hr_user", default='kilometers', tracking=True)
    sex = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ], groups="hr.group_hr_user", tracking=True, help="This is the legal sex recognized by the state.", string='Gender')
    allowed_country_state_ids = fields.Many2many("res.country.state", compute='_compute_allowed_country_state_ids',
                                                 groups="hr.group_hr_user")
    private_state_id = fields.Many2one(
        "res.country.state", string="Private State",
        domain="[('id', 'in', allowed_country_state_ids)]",
        groups="hr.group_hr_user", tracking=True)
    disabled = fields.Boolean(string="Disabled", help="If the employee is declared disabled by law",
                              groups="hr_payroll.group_hr_payroll_user", tracking=True)
    sim_card = fields.Binary(string="SIM Card Copy", groups="hr.group_hr_manager")
    internet_invoice = fields.Binary(string="Internet Subscription Invoice", groups="hr.group_hr_manager")

    sama_license_number = fields.Char(string="SAMA License Number")
    sama_license_expired_date = fields.Date(string="SAMA License Expired Date")
    tha_kha_license_number = fields.Char(string="THA KHA License Number")
    tha_kha_license_expired_date = fields.Date(string="THA KHA License Expired Date")
    tha_na_license_number = fields.Char(string="THA NA License Number")
    tha_na_license_expired_date = fields.Date(string="THA NA License Expired Date")
    mmc_specialist_license_number = fields.Char(string="Specialist License Number")
    mmc_specialist_license_expired_date = fields.Date(string="Specialist License Expired Date")
    graduation_certificate_bachelor = fields.Char(string="Graduation certificate, (Bachelor)")
    graduation_certificate_diploma = fields.Char(string="Graduation certificate, (Diploma)")
    graduation_certificate_master = fields.Char(string="Graduation certificate, (Master)")
    graduation_certificate_phd = fields.Char(string="Graduation certificate, (PhD, DrMedSc)")
    mmc_certificate_registration = fields.Char(string="MMC certificate of registration")
    certificate_other = fields.Char(string="Certificate (other)")
    current_bls_certification = fields.Char(string="Current BLS certification")
    current_pals_certification = fields.Char(string="Current PALS certification")
    house_hold_list = fields.Char(string="Household List")


    _visiting_professional_id_unique = models.Constraint(
        'UNIQUE(visiting_professional_id)',
        "Visiting Professional ID must be unique!",
    )


    @api.model
    def _get_marital_status_selection(self):
        return [
            ('single', self.env._('Single')),
            ('married', self.env._('Married')),
            ('cohabitant', self.env._('Legal Cohabitant')),
            ('widower', self.env._('Widower')),
            ('divorced', self.env._('Divorced')),
        ]

    @api.depends("private_country_id")
    def _compute_allowed_country_state_ids(self):
        versions_with_countries = self.filtered("private_country_id")
        for version in versions_with_countries:
            version.allowed_country_state_ids = version.private_country_id.state_ids
        if versions_without_countries := (self - versions_with_countries):
            states = self.env["res.country.state"].search([])
            for version in versions_without_countries:
                version.allowed_country_state_ids = states

    @api.depends('name')
    def _compute_legal_name(self):
        for employee in self:
            if not employee.legal_name:
                employee.legal_name = employee.name

    @api.depends('distance_home_work', 'distance_home_work_unit')
    def _compute_km_home_work(self):
        for version in self:
            version.km_home_work = version.distance_home_work * 1.609 if version.distance_home_work_unit == "miles" else version.distance_home_work

    @api.depends('birthday_public_display')
    def _compute_birthday_public_display_string(self):
        for employee in self:
            if employee.birthday and employee.birthday_public_display:
                employee.birthday_public_display_string = datetime.strftime(employee.birthday, "%d %B")
            else:
                employee.birthday_public_display_string = "hidden"

    def _get_age(self, target_date=None):
        self.ensure_one()
        if target_date is None:
            target_date = fields.Date.context_today(self.env.user)
        return relativedelta(target_date, self.birthday).years if self.birthday else 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("visiting_professional_id", "New") == "New":
                vals["visiting_professional_id"] = (
                        self.env["ir.sequence"].next_by_code(
                            "visiting.professional"
                        ) or "New"
                )
        return super().create(vals_list)

    @api.depends('birthday')
    def _compute_age(self):
        for record in self:
            record.age = record._get_age() if record.birthday else 0

    def generate_random_barcode(self):
        for employee in self:
            employee.barcode = '041' + "".join(choice(digits) for i in range(9))
