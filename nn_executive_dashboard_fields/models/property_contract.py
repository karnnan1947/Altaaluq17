# -*- coding: utf-8 -*-
from odoo import fields, models


class PropertyContract(models.Model):
    _inherit = 'property.contract'

    # Screen 06: renewal decision / negotiation stage. Empty means not started.
    renewal_status = fields.Selection([
        ('not_started', 'Not Started'),
        ('offered', 'Offered'),
        ('negotiating', 'Negotiating'),
        ('agreed', 'Agreed'),
        ('not_renewing', 'Not Renewing'),
    ], string="Renewal Status", tracking=True)
