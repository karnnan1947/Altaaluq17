# -*- coding: utf-8 -*-
from odoo import fields, models


class RealEstateProperty(models.Model):
    _inherit = 'real.estate.property'

    # Screen 06: the existing 'Maintenance Incharge' and 'HelpDesk Responsible' are text.
    responsible_user_id = fields.Many2one(
        'res.users', string="Responsible", tracking=True,
        domain=[('share', '=', False)],
        help="Person responsible for the property (today: leasing).")
