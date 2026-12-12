# -*- coding: utf-8 -*-
{
    'name': "Cll E-learning",

    'summary': "Cll E-learning",

    'description': """
        eLearning Enhancements & Skill Integration
        ==========================================

        **Key Features:**
        - Add course category and instructor name to eLearning courses.
        - Display instructor information on the learner’s course overview page.
        - Map courses with skill types and target skill levels.
        - Automatically update employee skills to 100% upon full course completion.
        - Calculate course progress based on content rules (video, quiz, document, image).
        - Customize attendee reports with learning hours, progress, and certification data.
        - Restrict eLearning access and permissions based on HR and Instructor roles.
        - Enroll attendees using employee selection instead of contact list.
        - Allow portal users without linked work emails to access assigned courses.
        - Configure entity-based certification templates with approval workflow.
        - Enable HR approval process for course publishing and content visibility.

        """,

    'author': "SMEi",
    'website': "https://www.smeintellect.com",
    'category': 'Survey',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['website_slides', 'survey','website_slides_forum','website_slides_survey'],

    # always loaded
    'data': [
        'data/survey_certification_template.xml',
        'data/mail_template_data.xml',
        'security/security.xml',
        'security/ir.access.csv',
        'views/survey_survey_views.xml',
        'views/slide_channel_views.xml',
        'views/survey_certification_views.xml',
        'views/slide_category_views.xml',
        'views/website_slides_templates_course.xml',
        'report/survey_certification_report.xml',
        'report/survey_certification_templates.xml',

    ],
    # only loaded in demonstration mode
    'assets': {
        'web.report_assets_common': [
            'cll_elearning/static/src/scss/survey_certification_report.scss',
            'cll_elearning/static/css/font.css',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',

}
