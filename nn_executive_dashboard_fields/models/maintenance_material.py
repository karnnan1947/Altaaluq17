# -*- coding: utf-8 -*-
from odoo import fields, models


class NnMaintenanceMaterial(models.Model):
    _inherit = 'nn.maintenance.material'

    # Screen 10: link the expense voucher to the project it is for. The link to the
    # maintenance request already exists (voucher lines -> 'Maintenance Request', and
    # claim.request.maintenance_id -> voucher), so only the project link is new.
    project_id = fields.Many2one('project.project', string="Project", tracking=True)
