# -*- coding: utf-8 -*-
from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    # Screen 08. Material overrun = more than 10% over budget; material delay = more
    # than 14 days late (rules applied by the dashboard).
    project_budget = fields.Monetary(string="Project Budget", currency_field='currency_id',
                                     tracking=True)
    delay_cause = fields.Selection([
        ('contractor', 'Contractor'),
        ('consultant', 'Consultant'),
        ('owner', 'Owner'),
        ('authority', 'Authority'),
    ], string="Delay Cause", tracking=True)
