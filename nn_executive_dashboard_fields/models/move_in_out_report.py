# -*- coding: utf-8 -*-
from odoo import models


class MoveInOutReport(models.Model):
    _inherit = 'move.in.out.report'

    def write(self, vals):
        res = super().write(vals)
        if vals.get('state') == 'approved':
            # An approved move-out starts the turnover clock of a unit that is already vacant.
            for report in self.filtered(lambda r: r.move_type == 'moveput' and r.date
                                        and r.subproperty_id.is_occupied == 'vacant'):
                unit = report.subproperty_id
                unit_vals = {'vacant_since': report.date}
                if not unit.turnover_status:
                    unit_vals['turnover_status'] = 'under_turnover'
                unit.write(unit_vals)
        return res
