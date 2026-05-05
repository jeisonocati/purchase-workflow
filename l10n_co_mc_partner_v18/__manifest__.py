# -*- coding: utf-8 -*-

{
    'name': 'l10n COL Partner',
    'summary': 'l10n COL Partner',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Accounting',
    'website': 'https://www.mc-software.com.co',
    'author': 'MC Software SAS',
    'license': 'LGPL-3',
    'support': 'mcsoftware00@gmail.com',
    'maintainer': 'MC Software',
    'application': False,
    'installable': True,
    'depends': [
        'base',
        'account',
        'contacts',
        'hr',
        'l10n_latam_base',
        'l10n_co',
        'base_vat',
        'base_address_extended',
        'product',
    ],
    'description': '''

========================

''',
    'data': [
        'data/res.partner.street.csv',
        'security/ir.model.access.csv',
        'security/security.xml',
        'wizard/generate_address_view.xml',
        'views/res_users_view.xml',
        'views/res_partner_view.xml',
        'views/hr_employee_view.xml',
        'views/l10n_latam_identification_type_view.xml',
        'views/res_city_view.xml',
        'views/res_ciiu_view.xml',
        'views/res_partner_street_view.xml',
        'views/res_bank_view.xml',
        'views/res_partner_bank_view.xml',
        'views/res_company_view.xml',
        'data/res.city.csv',
        'data/res.ciiu.csv',
        'data/l10n_latam.identification.type.csv',
    ],
    'qweb': [
    ]
}
