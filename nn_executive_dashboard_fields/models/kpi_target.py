# -*- coding: utf-8 -*-
from odoo import fields, models


class ExecutiveKpi(models.Model):
    """KPI dictionary (customer rule R-02): what each KPI means, how it is calculated,
    where the data comes from, who owns it, and its target."""
    _name = 'nn.executive.kpi'
    _description = 'Executive KPI'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, help="Short key the dashboard uses, e.g. collections.")
    screen = fields.Selection([
        ('01', '01 Overview'), ('02', '02 Exceptions'), ('03', '03 Decisions'), ('04', '04 Root Cause & CAPA'),
        ('05', '05 Financial Health'), ('06', '06 Property & Leasing'), ('07', '07 Maintenance Risk'),
        ('08', '08 Project Risk'), ('09', '09 Admin & Compliance'), ('10', '10 Supply & Inventory'),
    ])
    definition = fields.Text(translate=True)
    formula = fields.Text()
    source = fields.Char(help="Odoo menu or model the figure comes from.")
    owner_id = fields.Many2one('res.users', string='KPI Owner')
    unit = fields.Selection([('pct', '%'), ('qar', 'QAR'), ('count', 'Count'), ('days', 'Days')], default='count')
    direction = fields.Selection([('high', 'Higher is better'), ('low', 'Lower is better')], default='high', required=True)
    target = fields.Float(help="Default target, used when no monthly target is set.")
    amber = fields.Float(string='Amber From')
    red = fields.Float(string='Red From')
    active = fields.Boolean(default=True)
    target_line_ids = fields.One2many('nn.executive.kpi.target', 'kpi_id', string='Monthly Targets')

    _sql_constraints = [('code_uniq', 'unique(code)', 'The KPI code must be unique.')]


class ExecutiveKpiTarget(models.Model):
    """A target for one month, optionally per company - e.g. the monthly operating budget."""
    _name = 'nn.executive.kpi.target'
    _description = 'Executive KPI Monthly Target'
    _order = 'month desc, company_id'

    kpi_id = fields.Many2one('nn.executive.kpi', required=True, ondelete='cascade', index=True)
    month = fields.Date(required=True, help="First day of the month.")
    company_id = fields.Many2one('res.company', help="Leave empty for the group total.")
    target = fields.Float(required=True)

    _sql_constraints = [('kpi_month_company_uniq', 'unique(kpi_id, month, company_id)',
                         'One target per KPI, month and company.')]
