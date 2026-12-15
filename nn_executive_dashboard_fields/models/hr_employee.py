# -*- coding: utf-8 -*-
from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # Screen 09: was a text field (nn_hr_customization), so it could not be used for
    # expiry alerts and its "Driving R-Days" calculation failed. The column is converted
    # in place by pre_init_hook (see hooks.py).
    driving_license_expiry = fields.Date(string="Driving License Expiry")
