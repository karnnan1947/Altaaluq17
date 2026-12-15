# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PaymentCertificate(models.Model):
    _inherit = 'payment.certificate'

    # Screen 08: responsible person on the contractor contract. Defaults to the project's
    # Project Manager and can be changed.
    responsible_user_id = fields.Many2one(
        'res.users', string="Responsible", tracking=True,
        compute='_compute_responsible_user_id', store=True, readonly=False,
        domain=[('share', '=', False)])

    @api.depends('project_id', 'project_id.user_id')
    def _compute_responsible_user_id(self):
        for rec in self:
            # keep a manually chosen person when the project has no manager
            rec.responsible_user_id = rec.project_id.user_id or rec.responsible_user_id
