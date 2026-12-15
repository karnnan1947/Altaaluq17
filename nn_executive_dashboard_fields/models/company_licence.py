# -*- coding: utf-8 -*-
from odoo import fields, models

# Screen 09: responsible user on each company licence / permit / document
# (Al Taaluq: Mustafa, PRO / admin).
_HELP = "Person who renews this licence / permit / document."


class CommercialRegistration(models.Model):
    _inherit = 'nn.commercial.registration'

    responsible_user_id = fields.Many2one('res.users', string="Responsible", tracking=True,
                                          domain=[('share', '=', False)], help=_HELP)


class CommercialPermit(models.Model):
    _inherit = 'nn.commercial.permit'

    responsible_user_id = fields.Many2one('res.users', string="Responsible", tracking=True,
                                          domain=[('share', '=', False)], help=_HELP)


class EstablishmentCard(models.Model):
    _inherit = 'nn.establishment.card'

    responsible_user_id = fields.Many2one('res.users', string="Responsible", tracking=True,
                                          domain=[('share', '=', False)], help=_HELP)


class CompanyDocs(models.Model):
    _inherit = 'nn.company.docs'

    responsible_user_id = fields.Many2one('res.users', string="Responsible", tracking=True,
                                          domain=[('share', '=', False)], help=_HELP)
