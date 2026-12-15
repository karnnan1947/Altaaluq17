# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models

# Turnover target per category, confirmed by Al Taaluq (Screen 06 Q6, workflow section 13).
TURNOVER_TARGET_DAYS = {'flat': 7, 'villa': 15}


class RealEstateSubProperty(models.Model):
    _inherit = 'real.estate.subproperty'

    vacant_since = fields.Date(
        string="Vacant Since", tracking=True,
        help="Set automatically when the unit becomes vacant: the move-out date or the end "
             "date of the last contract. Cleared when the unit is occupied again.")
    turnover_status = fields.Selection([
        ('under_turnover', 'Under Turnover'),
        ('ready', 'Ready to Rent'),
    ], string="Turnover Status", tracking=True,
        help="Vacant units only. Set to Under Turnover automatically when the unit becomes "
             "vacant; set Ready to Rent when the turnover work is finished.")
    ready_date = fields.Date(string="Ready Date", tracking=True,
                             help="Filled in automatically when the status becomes Ready to Rent.")
    turnover_category = fields.Selection([
        ('flat', 'Flat (7 days)'),
        ('villa', 'Whole Villa (15 days)'),
    ], string="Turnover Category", compute='_compute_turnover_category', store=True,
        readonly=False, help="Suggested from the unit type; can be changed.")
    turnover_target_days = fields.Integer(string="Turnover Target (days)",
                                          compute='_compute_turnover_target_days', store=True)
    turnover_days = fields.Integer(string="Turnover Days", compute='_compute_turnover_days',
                                   help="Days from Vacant Since to the ready date (or today).")
    turnover_overdue = fields.Boolean(string="Turnover Past Target",
                                      compute='_compute_turnover_days',
                                      search='_search_turnover_overdue')

    @api.depends('type_id', 'type_id.name')
    def _compute_turnover_category(self):
        for unit in self:
            name = (unit.type_id.name or '').lower()
            # unit types in use include "Villa" and "Vila "
            unit.turnover_category = 'villa' if 'vil' in name else 'flat'

    @api.depends('turnover_category')
    def _compute_turnover_target_days(self):
        for unit in self:
            unit.turnover_target_days = TURNOVER_TARGET_DAYS.get(unit.turnover_category, 0)

    @api.depends('vacant_since', 'ready_date', 'turnover_status', 'turnover_target_days')
    def _compute_turnover_days(self):
        today = fields.Date.context_today(self)
        for unit in self:
            if unit.turnover_status and unit.vacant_since:
                end = unit.ready_date if unit.turnover_status == 'ready' and unit.ready_date else today
                unit.turnover_days = max((end - unit.vacant_since).days, 0)
            else:
                unit.turnover_days = 0
            unit.turnover_overdue = bool(unit.turnover_status == 'under_turnover'
                                         and unit.turnover_target_days
                                         and unit.turnover_days > unit.turnover_target_days)

    def _search_turnover_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        domains = []
        for category, days in TURNOVER_TARGET_DAYS.items():
            domains.append(['&', ('turnover_category', '=', category),
                            ('vacant_since', '<', today - timedelta(days=days))])
        overdue = ['&', ('turnover_status', '=', 'under_turnover'),
                   '|'] + domains[0] + domains[1]
        positive = (operator == '=') == bool(value)
        if positive:
            return overdue
        return [('id', 'not in', self._search(overdue))]

    def _last_vacating_date(self, today):
        """Latest move-out or contract end on or before today, or False."""
        self.ensure_one()
        contract = self.env['property.contract'].sudo().search([
            ('subproperty_id', '=', self.id),
            ('state', 'in', ('approved', 'expired', 'renew')),
            ('contract_date_to', '<=', today),
        ], order='contract_date_to desc', limit=1)
        move_out = self.env['move.in.out.report'].sudo().search([
            ('subproperty_id', '=', self.id),
            ('move_type', '=', 'moveput'),
            ('state', '=', 'approved'),
            ('date', '<=', today),
        ], order='date desc', limit=1)
        dates = [d for d in (contract.contract_date_to, move_out.date) if d]
        return max(dates) if dates else False

    @api.model_create_multi
    def create(self, vals_list):
        today = fields.Date.context_today(self)
        for vals in vals_list:
            if vals.get('is_occupied', 'vacant') == 'vacant' and not vals.get('vacant_since'):
                vals['vacant_since'] = today
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('turnover_status') == 'ready' and 'ready_date' not in vals:
            vals = dict(vals, ready_date=fields.Date.context_today(self))
        if 'is_occupied' not in vals:
            return super().write(vals)

        before = {unit.id: unit.is_occupied for unit in self}
        res = super().write(vals)
        today = fields.Date.context_today(self)
        if vals['is_occupied'] == 'vacant':
            for unit in self.filtered(lambda u: before[u.id] != 'vacant'):
                # A tenant left: the clock starts at the move-out / contract end.
                # Coming from Allocated, the vacancy starts today.
                start = unit._last_vacating_date(today) if before[unit.id] == 'occupied' else False
                unit.write({
                    'vacant_since': start or today,
                    'turnover_status': 'under_turnover',
                    'ready_date': False,
                })
        else:
            self.filtered(lambda u: before[u.id] == 'vacant').write({
                'vacant_since': False,
                'turnover_status': False,
                'ready_date': False,
            })
        return res
