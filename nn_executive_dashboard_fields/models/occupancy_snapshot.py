# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class OccupancySnapshot(models.Model):
    """Occupancy per company at each month end.

    Unit status (occupied / vacant / allocated) is only kept as today's value, so the
    occupancy trend on screens 01 and 06 cannot be rebuilt reliably later. A daily job
    refreshes the current month's row; the row of a past month keeps its month-end figure.
    """
    _name = 'nn.occupancy.snapshot'
    _description = 'Monthly Occupancy Snapshot'
    _order = 'month desc, company_id'

    month = fields.Date(required=True, index=True, help="First day of the month.")
    company_id = fields.Many2one('res.company', required=True, index=True)
    occupied = fields.Integer()
    vacant = fields.Integer()
    allocated = fields.Integer(help="Company-reserved units; excluded from rentable units.")
    rentable = fields.Integer(compute='_compute_rate', store=True)
    occupancy_rate = fields.Float(compute='_compute_rate', store=True, group_operator='avg', digits=(5, 1),
                                  help="Occupied / (occupied + vacant), in %.")
    taken_on = fields.Date(help="Day the figures were last refreshed.")

    _sql_constraints = [('month_company_uniq', 'unique(month, company_id)', 'One snapshot per company and month.')]

    @api.depends('occupied', 'vacant')
    def _compute_rate(self):
        for rec in self:
            rec.rentable = rec.occupied + rec.vacant
            rec.occupancy_rate = round(rec.occupied * 100.0 / rec.rentable, 1) if rec.rentable else 0.0

    @api.model
    def _cron_take_snapshot(self):
        today = fields.Date.context_today(self)
        month = today.replace(day=1)
        Unit = self.env['real.estate.subproperty'].sudo().with_context(active_test=True)
        counts = {}
        for row in Unit.read_group([('company_id', '!=', False)], ['company_id', 'is_occupied'],
                                   ['company_id', 'is_occupied'], lazy=False):
            counts.setdefault(row['company_id'][0], {})[row['is_occupied']] = row['__count']
        for company_id, c in counts.items():
            vals = {'occupied': c.get('occupied', 0), 'vacant': c.get('vacant', 0),
                    'allocated': c.get('allocated', 0), 'taken_on': today}
            snap = self.sudo().search([('month', '=', month), ('company_id', '=', company_id)], limit=1)
            if snap:
                snap.write(vals)
            else:
                self.sudo().create(dict(vals, month=month, company_id=company_id))
        return True
