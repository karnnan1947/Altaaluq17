# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models

# Hours from the claim date, per priority, as confirmed by Al Taaluq (Screen 07 Q1):
# Urgent ('1'): fixed within 24 h. Normal ('2'): response 24 h, resolution 72 h.
SLA_HOURS = {
    '1': {'response': 24, 'resolution': 24},
    '2': {'response': 24, 'resolution': 72},
}

BLOCKER_REASONS = [
    ('spare_parts', 'Spare Parts'),
    ('approval', 'Approval'),
    ('tenant_access', 'Tenant Access'),
    ('contractor', 'Contractor'),
    ('other', 'Other'),
]


class ClaimRequest(models.Model):
    _inherit = 'claim.request'

    # --- SLA (Screens 01 and 07)
    sla_response_deadline = fields.Datetime(
        string="SLA Response Deadline", compute='_compute_sla_deadlines', store=True,
        help="Claim date plus the response time for the priority.")
    sla_resolution_deadline = fields.Datetime(
        string="SLA Deadline", compute='_compute_sla_deadlines', store=True,
        help="Claim date plus the resolution time for the priority: "
             "Urgent 24 hours, Normal 72 hours.")
    sla_overdue = fields.Boolean(
        string="Past SLA", compute='_compute_sla_overdue', search='_search_sla_overdue',
        help="Not completed and the SLA deadline has passed.")

    # --- Blocker (Screen 07)
    blocker_reason = fields.Selection(BLOCKER_REASONS, string="Blocker Reason", tracking=True)
    blocker_owner_id = fields.Many2one('res.users', string="Blocker Owner", tracking=True)

    # --- Verified repair (Screen 07)
    tenant_confirmed = fields.Boolean(string="Tenant Confirmed", tracking=True,
                                      help="Tenant confirmed the repair (call / WhatsApp).")
    tenant_confirmation_date = fields.Date(
        string="Tenant Confirmation Date", compute='_compute_tenant_confirmation_date',
        store=True, readonly=False)
    supervisor_checked = fields.Boolean(string="Supervisor Checked", tracking=True,
                                        help="Required for urgent requests.")
    is_reopened = fields.Boolean(string="Reopened", tracking=True,
                                 help="The repair failed and the request was opened again.")

    @api.depends('claim_date', 'priority')
    def _compute_sla_deadlines(self):
        for rec in self:
            hours = SLA_HOURS.get(rec.priority)
            if rec.claim_date and hours:
                rec.sla_response_deadline = rec.claim_date + timedelta(hours=hours['response'])
                rec.sla_resolution_deadline = rec.claim_date + timedelta(hours=hours['resolution'])
            else:
                rec.sla_response_deadline = False
                rec.sla_resolution_deadline = False

    @api.depends('sla_resolution_deadline', 'state')
    def _compute_sla_overdue(self):
        now = fields.Datetime.now()
        for rec in self:
            rec.sla_overdue = bool(rec.state != 'done' and rec.sla_resolution_deadline
                                   and rec.sla_resolution_deadline < now)

    def _search_sla_overdue(self, operator, value):
        overdue = [('state', '!=', 'done'),
                   ('sla_resolution_deadline', '!=', False),
                   ('sla_resolution_deadline', '<', fields.Datetime.now())]
        positive = (operator == '=') == bool(value)
        if positive:
            return overdue
        return ['|', '|', ('state', '=', 'done'),
                ('sla_resolution_deadline', '=', False),
                ('sla_resolution_deadline', '>=', fields.Datetime.now())]

    @api.depends('tenant_confirmed')
    def _compute_tenant_confirmation_date(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if not rec.tenant_confirmed:
                rec.tenant_confirmation_date = False
            else:
                rec.tenant_confirmation_date = rec.tenant_confirmation_date or today
