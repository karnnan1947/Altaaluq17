# -*- coding: utf-8 -*-
{
    'name': "Executive Dashboard - Data Fields",

    'summary': "Fields Al Taaluq confirmed in the Executive Dashboard data mapping",

    'description': """
Adds the fields the Executive Dashboard needs that are not recorded in Odoo today, as
confirmed by Al Taaluq in "Executive Dashboard Data Mapping - Rev Option 1 - Al Taaluq input":

* Maintenance requests: SLA deadlines from the priority, blocker reason / owner,
  tenant confirmation, supervisor check and a Reopened tick.
* Units: Vacant since, turnover status (Under Turnover / Ready to Rent), ready date and
  turnover target (Flat 7 days / Whole Villa 15 days).
* Contracts: renewal status.
* Properties and company licences / permits / docs: responsible user.
* Projects: budget and delay cause. Contractor contracts: responsible person.
* Employees: driving licence expiry becomes a date field.
* Expense vouchers: link to a project.
* Monthly occupancy record per company, refreshed daily by a scheduled job, so the
  occupancy trend is kept from go-live.
* KPI dictionary with targets and colour bands (rule R-02), with optional monthly
  targets per company (e.g. the monthly operating budget). Seeded with the confirmed targets.

The registers (Exception, Decision, CAPA, Admin case, PRO transaction) are separate work
and are not part of this module.
    """,

    'author': "AGM",
    'category': 'Real Estate',
    'version': '17.0.1.1.0',
    'license': 'LGPL-3',

    'depends': [
        'project',
        'nn_property_management',
        'nn_maintenance_work',
        'nn_thirdparty_contract',
        'nn_hr_customization',
    ],

    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron.xml',
        'data/kpi_data.xml',
        'views/executive_data_views.xml',
        'views/claim_request_views.xml',
        'views/real_estate_subproperty_views.xml',
        'views/property_contract_views.xml',
        'views/real_estate_property_views.xml',
        'views/company_licence_views.xml',
        'views/project_views.xml',
        'views/maintenance_material_views.xml',
    ],

    'pre_init_hook': 'pre_init_hook',
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
