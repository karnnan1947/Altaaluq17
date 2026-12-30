# -*- coding: utf-8 -*-
"""Executive registers confirmed in the data mapping (section 3 of the scope):
Exceptions, Decision Log, CAPA, Admin Cases and PRO Transactions.

Every register has an "Is Demo" tick. Demo records are created once by
_load_demo_data() so the dashboard can be shown before real data exists, and
Executive > Configuration > Remove Demo Data deletes them all.
"""
from datetime import timedelta

from odoo import _, api, fields, models

SEVERITY = [('critical', 'Critical'), ('high', 'High'), ('medium', 'Medium'), ('low', 'Low')]
DEPARTMENTS = [
    ('finance', 'Finance'), ('admin', 'Admin / Compliance'), ('hr', 'HR'),
    ('leasing', 'Leasing'), ('maintenance', 'Maintenance'), ('projects', 'Projects'),
]

# Odoo records an exception can point to, offered only when the model is installed.
SOURCE_MODELS = [
    ('claim.request', 'Maintenance Request'),
    ('account.move', 'Invoice / Bill'),
    ('nn.pdc.cheque', 'Cheque'),
    ('property.contract', 'Contract'),
    ('real.estate.subproperty', 'Unit'),
    ('nn.commercial.registration', 'Commercial Registration'),
    ('nn.commercial.permit', 'Commercial Permit'),
    ('nn.establishment.card', 'Establishment Card'),
    ('nn.company.docs', 'Company Document'),
    ('fleet.vehicle', 'Vehicle'),
    ('hr.employee', 'Employee'),
    ('project.project', 'Project'),
]
REGISTER_MODELS = [
    'nn.executive.exception', 'nn.executive.decision', 'nn.executive.capa',
    'nn.executive.admin.case', 'nn.executive.pro.transaction',
]
DEMO_PARAM = 'nn_executive_dashboard_fields.demo_loaded'


class ExecutiveRegisterMixin(models.AbstractModel):
    _name = 'nn.executive.register.mixin'
    _description = 'Executive Register (common fields)'

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default=lambda self: _('New'))
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company, index=True)
    is_demo = fields.Boolean(string="Demo Record", copy=False, index=True,
                             help="Sample record for the dashboard demo. "
                                  "Executive > Configuration > Remove Demo Data deletes it.")

    @api.model_create_multi
    def create(self, vals_list):
        code = self._name
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(code) or _('New')
        return super().create(vals_list)

    # ---------- demo data ----------
    @api.model
    def action_remove_demo_data(self):
        """Delete every demo record in all five registers."""
        total = 0
        for model in REGISTER_MODELS:
            recs = self.env[model].sudo().with_context(active_test=False).search([('is_demo', '=', True)])
            total += len(recs)
            recs.unlink()
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': _("Demo data removed"), 'type': 'success', 'sticky': False,
                       'message': _("%s demo records deleted.", total)},
        }

    @api.model
    def action_load_demo_data(self):
        """Create the demo records again (only when none exist)."""
        self.env['ir.config_parameter'].sudo().set_param(DEMO_PARAM, False)
        self._load_demo_data()
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': _("Demo data"), 'type': 'info', 'sticky': False,
                       'message': _("Demo records are in place.")},
        }

    @api.model
    def _load_demo_data(self):
        """Called from data/executive_registers_demo.xml on install / upgrade. Runs once:
        after Remove Demo Data the records are not created again on the next upgrade."""
        ICP = self.env['ir.config_parameter'].sudo()
        if ICP.get_param(DEMO_PARAM):
            return
        if any(self.env[m].sudo().search_count([('is_demo', '=', True)]) for m in REGISTER_MODELS):
            ICP.set_param(DEMO_PARAM, '1')
            return
        # No followers, chatter messages or "assigned to you" e-mails for demo records.
        self.env['nn.executive.exception'].sudo().with_context(
            tracking_disable=True, mail_create_nosubscribe=True, mail_auto_subscribe_no_notify=True,
        )._create_demo_records()
        ICP.set_param(DEMO_PARAM, '1')

    @api.model
    def _demo_user(self, *names):
        """First active user whose name contains one of the names, else the current user."""
        Users = self.env['res.users'].sudo()
        for nm in names:
            user = Users.search([('name', 'ilike', nm), ('share', '=', False)], limit=1)
            if user:
                return user.id
        admin = self.env.ref('base.user_admin', raise_if_not_found=False)
        return admin.id if admin else self.env.user.id


class ExecutiveException(models.Model):
    _name = 'nn.executive.exception'
    _description = 'Executive Exception'
    _inherit = ['nn.executive.register.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'severity_rank, due_date, id desc'

    title = fields.Char(string="Issue", required=True, tracking=True)
    department = fields.Selection(DEPARTMENTS, string="Department", required=True, tracking=True)
    severity = fields.Selection(SEVERITY, string="Severity", required=True, default='medium', tracking=True,
                                help="Critical: legal or safety risk, loss above QAR 50,000 or an expired licence. "
                                     "High: rent not collected in its period or an urgent SLA breach. "
                                     "Medium: other overdue items. Low: for information.")
    severity_rank = fields.Integer(compute='_compute_severity_rank', store=True)
    priority = fields.Selection([('0', 'Normal'), ('1', 'High'), ('2', 'Very High')], string="Priority", default='0')
    stage = fields.Selection([('new', 'New'), ('in_progress', 'In Progress'), ('blocked', 'Blocked'), ('closed', 'Closed')],
                             string="Stage", default='new', required=True, tracking=True)
    impact = fields.Text(string="Impact")
    amount = fields.Monetary(string="Amount at Risk", currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)
    original_due_date = fields.Date(string="Original Due Date", tracking=True)
    revised_due_date = fields.Date(string="Revised Due Date", tracking=True)
    due_date = fields.Date(string="Due Date", compute='_compute_due_date', store=True,
                           help="Revised Due Date when set, otherwise the Original Due Date.")
    reason = fields.Text(string="Reason")
    responsible_id = fields.Many2one('res.users', string="Responsible", tracking=True)
    blocker_owner_id = fields.Many2one('res.users', string="Blocker Owner")
    next_action = fields.Char(string="Next Action")
    escalated = fields.Boolean(string="Escalated", tracking=True,
                               help="Raised to management: not closed within the agreed days (7).")
    escalated_on = fields.Date(string="Escalated On")
    source_ref = fields.Reference(selection='_selection_source_models', string="Source Record",
                                  help="The cheque, invoice, request, licence, contract or unit this exception is about.")
    rule = fields.Char(string="Created by Rule", readonly=True,
                       help="The automatic rule that raised this exception, empty when entered by hand.")
    closed_on = fields.Date(string="Closed On", readonly=True)
    is_overdue = fields.Boolean(string="Overdue", compute='_compute_is_overdue', search='_search_is_overdue')
    decision_ids = fields.One2many('nn.executive.decision', 'exception_id', string="Decisions")
    decision_count = fields.Integer(compute='_compute_decision_count')

    @api.model
    def _selection_source_models(self):
        return [(m, label) for m, label in SOURCE_MODELS if m in self.env]

    @api.depends('severity')
    def _compute_severity_rank(self):
        rank = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        for rec in self:
            rec.severity_rank = rank.get(rec.severity, 9)

    @api.depends('original_due_date', 'revised_due_date')
    def _compute_due_date(self):
        for rec in self:
            rec.due_date = rec.revised_due_date or rec.original_due_date

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_overdue = rec.stage != 'closed' and bool(rec.due_date) and rec.due_date < today

    def _search_is_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        domain = [('stage', '!=', 'closed'), ('due_date', '<', today)]
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        return domain if positive else ['|', '|', ('stage', '=', 'closed'), ('due_date', '=', False), ('due_date', '>=', today)]

    def _compute_decision_count(self):
        for rec in self:
            rec.decision_count = len(rec.decision_ids)

    def write(self, vals):
        if vals.get('stage') == 'closed':
            vals.setdefault('closed_on', fields.Date.context_today(self))
        elif vals.get('stage'):
            vals['closed_on'] = False
        if vals.get('escalated'):
            vals.setdefault('escalated_on', fields.Date.context_today(self))
        return super().write(vals)

    def action_open_decisions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _("Decisions"), 'res_model': 'nn.executive.decision',
            'view_mode': 'tree,form', 'domain': [('exception_id', '=', self.id)],
            'context': {'default_exception_id': self.id},
        }

    def action_open_source(self):
        self.ensure_one()
        if not self.source_ref:
            return False
        return {'type': 'ir.actions.act_window', 'res_model': self.source_ref._name,
                'res_id': self.source_ref.id, 'view_mode': 'form', 'target': 'current'}

    # ---------- demo records for all five registers ----------
    @api.model
    def _create_demo_records(self):
        today = fields.Date.context_today(self)
        d = lambda n: today + timedelta(days=n)
        U = self._demo_user
        pro, rugmini, iqbal, saad, irfan = U('Mustafa', 'PRO'), U('Rugmini'), U('Iqbal'), U('Saad'), U('Irfan')
        bassem, hassen = U('Bassem'), U('Hassen')

        def first(model, domain=None):
            if model not in self.env:
                return False
            return self.env[model].sudo().search(domain or [], limit=1)

        def ref(rec):
            return '%s,%s' % (rec._name, rec.id) if rec else False

        # Demo records belong to the property company that owns the most units (not the install
        # user's company), or to the company of the record they point to.
        main_co = self.env.company.id
        if 'real.estate.subproperty' in self.env:
            groups = self.env['real.estate.subproperty'].sudo().read_group(
                [('company_id', '!=', False)], ['company_id'], ['company_id'], orderby='company_id_count desc', limit=1)
            if groups:
                main_co = groups[0]['company_id'][0]

        def co(rec):
            return rec.company_id.id if rec and 'company_id' in rec._fields and rec.company_id else main_co

        permit = first('nn.commercial.permit')
        vehicle = first('fleet.vehicle')
        claim = first('claim.request', [('priority', '=', '1')]) or first('claim.request')
        unit = first('real.estate.subproperty', [('is_occupied', '=', 'vacant')])
        contract = first('property.contract', [('state', '=', 'approved')])
        common = {'is_demo': True, 'company_id': main_co}

        Exc = self.env['nn.executive.exception'].sudo().with_context(self.env.context)
        exc = Exc.create([
            dict(common, title="Commercial permit expired", department='admin', severity='critical', stage='in_progress',
                 original_due_date=d(-20), responsible_id=pro, next_action="Renew at the Ministry; closed by management",
                 escalated=True, source_ref=ref(permit), company_id=co(permit), impact="Company cannot sign new contracts until renewed."),
            dict(common, title="Vehicle Istimara expired", department='admin', severity='critical', stage='new',
                 original_due_date=d(-6), responsible_id=pro, next_action="Renew the Istimara", source_ref=ref(vehicle), company_id=co(vehicle)),
            dict(common, title="Urgent AC repair past SLA", department='maintenance', severity='high', stage='blocked',
                 original_due_date=d(-3), responsible_id=bassem, blocker_owner_id=iqbal, reason="Waiting for the spare part",
                 next_action="Approve the spare part purchase", source_ref=ref(claim), company_id=co(claim)),
            dict(common, title="Unit turnover past target (7 days)", department='leasing', severity='medium', stage='in_progress',
                 original_due_date=d(-9), revised_due_date=d(4), responsible_id=hassen,
                 next_action="Finish painting; mark Ready to Rent", source_ref=ref(unit), company_id=co(unit)),
            dict(common, title="Lease ending in 45 days, no renewal decision", department='leasing', severity='medium',
                 stage='new', original_due_date=d(15), responsible_id=rugmini, next_action="Offer renewal to the tenant",
                 source_ref=ref(contract), company_id=co(contract)),
            dict(common, title="Employee QID expiring", department='hr', severity='medium', stage='closed',
                 original_due_date=d(-30), responsible_id=pro, next_action="Renewed"),
        ])

        Dec = self.env['nn.executive.decision'].sudo().with_context(self.env.context)
        Dec.create([
            dict(common, title="Approve rent reduction for long-vacant villa units", decision_type='rent_discount',
                 decision_maker_id=saad, request_date=d(-12), deadline=d(3), status='awaiting', exception_id=exc[3].id,
                 options="A) Reduce rent 10%  B) Keep rent and add free month  C) No change"),
            dict(common, title="Approve spare part purchase above limit (AC compressor)", decision_type='cost_approval',
                 decision_maker_id=saad, request_date=d(-5), deadline=d(-1), status='awaiting', exception_id=exc[2].id),
            dict(common, title="Accept tenant request to split the payment into 4 cheques", decision_type='tenant_approval',
                 decision_maker_id=rugmini, request_date=d(-4), deadline=d(5), status='awaiting'),
            dict(common, title="Escalate unpaid rent case to Legal", decision_type='legal_escalation',
                 decision_maker_id=saad, request_date=d(-15), deadline=d(-6), status='awaiting'),
            dict(common, title="Approve contractor change on a delayed project", decision_type='project_variation',
                 decision_maker_id=saad, request_date=d(-30), deadline=d(-20), decision_date=d(-18), status='approved',
                 implementation_owner_id=irfan, progress=40),
            dict(common, title="Renew building insurance with a new provider", decision_type='cost_approval',
                 decision_maker_id=saad, request_date=d(-25), deadline=d(-15), decision_date=d(-16), status='approved',
                 implementation_owner_id=iqbal, progress=70),
            dict(common, title="Waive late fee for long-standing tenant", decision_type='rent_discount',
                 decision_maker_id=rugmini, request_date=d(-40), deadline=d(-33), decision_date=d(-34), status='implemented',
                 implementation_owner_id=rugmini, progress=100),
            dict(common, title="Approve variation for extra fit-out works", decision_type='project_variation',
                 decision_maker_id=saad, request_date=d(-60), deadline=d(-50), decision_date=d(-52), status='verified',
                 implementation_owner_id=irfan, progress=100, verified_by_id=saad, verified_on=d(-20),
                 evidence="Signed variation order attached"),
            dict(common, title="Approve tenant move to a larger unit", decision_type='tenant_approval',
                 decision_maker_id=rugmini, request_date=d(-45), deadline=d(-40), decision_date=d(-41), status='verified',
                 implementation_owner_id=rugmini, progress=100, verified_by_id=rugmini, verified_on=d(-30),
                 evidence="New contract in PMS"),
            dict(common, title="Reject discount request for short lease", decision_type='rent_discount',
                 decision_maker_id=saad, request_date=d(-20), deadline=d(-14), decision_date=d(-15), status='rejected'),
        ])

        Capa = self.env['nn.executive.capa'].sudo().with_context(self.env.context)
        units = self.env['real.estate.subproperty'].sudo().search([], limit=4) if 'real.estate.subproperty' in self.env else []
        u = lambda i: units[i].id if len(units) > i else False
        Team = self.env['team.mainteance'].sudo()
        team_a = Team.search([('name', '=ilike', 'A')], limit=1).id or False
        team_b = Team.search([('name', '=ilike', 'B')], limit=1).id or False
        Capa.create([
            dict(common, title="AC units failing repeatedly", subproperty_id=u(0), team_id=team_a,
                 root_cause="Filters not cleaned; units overloaded in summer", corrective_action="Replace filters and gas top-up",
                 preventive_action="Quarterly AC service plan", responsible_id=bassem, deadline=d(10), status='in_progress'),
            dict(common, title="Recurring plumbing leaks", subproperty_id=u(1), team_id=team_b,
                 root_cause="Old pipe joints", corrective_action="Replace the joints in the bathroom line",
                 preventive_action="Check joints at every turnover", responsible_id=hassen, deadline=d(-4), status='open'),
            dict(common, title="Electrical trips in labour accommodation", subproperty_id=u(2), team_id=team_a,
                 root_cause="Overloaded circuit", corrective_action="Split the circuit", responsible_id=bassem,
                 deadline=d(20), status='open'),
            dict(common, title="Door locks breaking", subproperty_id=u(3), team_id=team_b,
                 root_cause="Low-quality locks", corrective_action="Fit heavy-duty locks",
                 preventive_action="Use the approved lock model only", responsible_id=hassen, deadline=d(-70),
                 status='closed', closed_on=d(-100), effectiveness_result='effective'),
            dict(common, title="Water heater failures", team_id=team_a,
                 root_cause="Thermostat faults", corrective_action="Replace thermostats",
                 preventive_action="Yearly heater check", responsible_id=bassem, deadline=d(-120),
                 status='closed', closed_on=d(-130), effectiveness_result='not_effective'),
        ])

        Adm = self.env['nn.executive.admin.case'].sudo().with_context(self.env.context)
        Adm.create([
            dict(common, subject="Renew building completion certificate (AB01)", category='licence', responsible_id=pro,
                 deadline=d(-8), status='in_progress'),
            dict(common, subject="Reply to municipality letter on signage", category='letter', responsible_id=pro,
                 deadline=d(-2), status='open'),
            dict(common, subject="Update company insurance policy schedule", category='insurance', responsible_id=iqbal,
                 deadline=d(12), status='open'),
            dict(common, subject="Register new tenancy contracts with Baladiya", category='government', responsible_id=pro,
                 deadline=d(6), status='in_progress'),
            dict(common, subject="File annual trade licence documents", category='licence', responsible_id=pro,
                 deadline=d(-25), status='done'),
        ])

        Pro = self.env['nn.executive.pro.transaction'].sudo().with_context(self.env.context)
        Pro.create([
            dict(common, transaction_type='visa', entity="Ministry of Interior", pro_id=pro, officer="Visa section",
                 stage='submitted', request_date=d(-10), submitted_date=d(-7), due_date=d(5)),
            dict(common, transaction_type='qid', entity="Ministry of Interior", pro_id=pro, stage='under_process',
                 request_date=d(-20), submitted_date=d(-15), due_date=d(-2)),
            dict(common, transaction_type='cr_renewal', entity="Ministry of Commerce and Industry", pro_id=pro,
                 stage='requested', request_date=d(-3), due_date=d(20)),
            dict(common, transaction_type='baladiya', entity="Baladiya (municipality)", pro_id=pro, stage='under_process',
                 request_date=d(-30), submitted_date=d(-25), due_date=d(-10)),
            dict(common, transaction_type='kahramaa', entity="Kahramaa", pro_id=pro, stage='submitted',
                 request_date=d(-6), submitted_date=d(-4), due_date=d(10)),
            dict(common, transaction_type='civil_defence', entity="Civil Defence", pro_id=pro, stage='requested',
                 request_date=d(-2), due_date=d(25)),
            dict(common, transaction_type='trade_licence', entity="Ministry of Commerce and Industry", pro_id=pro,
                 stage='completed', request_date=d(-40), submitted_date=d(-35), due_date=d(-20), completed_date=d(-22)),
            dict(common, transaction_type='visa', entity="Ministry of Interior", pro_id=pro, stage='rejected',
                 request_date=d(-25), submitted_date=d(-22), due_date=d(-12), note="Missing attested degree"),
        ])
        return True


class ExecutiveDecision(models.Model):
    _name = 'nn.executive.decision'
    _description = 'Executive Decision'
    _inherit = ['nn.executive.register.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'deadline, id desc'

    title = fields.Char(string="Decision / Required Input", required=True, tracking=True)
    decision_type = fields.Selection([
        ('tenant_approval', 'Tenant Approval'), ('rent_discount', 'Rent Discount / Exception'),
        ('cost_approval', 'Cost Approval Above Limit'), ('legal_escalation', 'Legal Escalation'),
        ('project_variation', 'Project Variation'), ('other', 'Other'),
    ], string="Type", required=True, default='other', tracking=True)
    exception_id = fields.Many2one('nn.executive.exception', string="Linked Exception", ondelete='set null')
    options = fields.Text(string="Options")
    decision_maker_id = fields.Many2one('res.users', string="Decision Maker", tracking=True,
                                        help="Agreed decision makers: Mr. Saad and Rugmini.")
    request_date = fields.Date(string="Request Date", default=fields.Date.context_today)
    deadline = fields.Date(string="Deadline", tracking=True)
    decision_date = fields.Date(string="Decision Date", tracking=True)
    decision = fields.Text(string="Decision")
    implementation_owner_id = fields.Many2one('res.users', string="Implementation Owner", tracking=True)
    progress = fields.Integer(string="Progress (%)")
    status = fields.Selection([
        ('awaiting', 'Awaiting Decision'), ('approved', 'Approved, to Implement'), ('rejected', 'Rejected'),
        ('implemented', 'Implemented'), ('verified', 'Verified'),
    ], string="Status", default='awaiting', required=True, tracking=True)
    evidence = fields.Char(string="Evidence", help="What proves it was done; attach files in the chatter.")
    verified_by_id = fields.Many2one('res.users', string="Verified By",
                                     help="The requester's department head.")
    verified_on = fields.Date(string="Verified On")
    verified = fields.Boolean(string="Verified", compute='_compute_verified', store=True)
    is_overdue = fields.Boolean(string="Overdue", compute='_compute_is_overdue', search='_search_is_overdue')
    cycle_days = fields.Integer(string="Cycle Time (days)", compute='_compute_cycle_days', store=True,
                                help="Days from the request to the decision.")

    @api.depends('status')
    def _compute_verified(self):
        for rec in self:
            rec.verified = rec.status == 'verified'

    @api.depends('request_date', 'decision_date')
    def _compute_cycle_days(self):
        for rec in self:
            rec.cycle_days = (rec.decision_date - rec.request_date).days if rec.request_date and rec.decision_date else 0

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_overdue = rec.status == 'awaiting' and bool(rec.deadline) and rec.deadline < today

    def _search_is_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        domain = [('status', '=', 'awaiting'), ('deadline', '<', today)]
        return domain if positive else ['|', '|', ('status', '!=', 'awaiting'), ('deadline', '=', False), ('deadline', '>=', today)]

    def write(self, vals):
        if vals.get('status') in ('approved', 'rejected') and 'decision_date' not in vals:
            vals['decision_date'] = fields.Date.context_today(self)
        if vals.get('status') == 'verified':
            vals.setdefault('verified_on', fields.Date.context_today(self))
            vals.setdefault('verified_by_id', self.env.user.id)
        return super().write(vals)

    def action_approve(self):
        self.write({'status': 'approved'})

    def action_reject(self):
        self.write({'status': 'rejected'})

    def action_implemented(self):
        self.write({'status': 'implemented', 'progress': 100})

    def action_verify(self):
        self.write({'status': 'verified'})


class ExecutiveCapa(models.Model):
    _name = 'nn.executive.capa'
    _description = 'Corrective and Preventive Action (CAPA)'
    _inherit = ['nn.executive.register.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'deadline, id desc'

    title = fields.Char(string="Problem", required=True, tracking=True)
    subproperty_id = fields.Many2one('real.estate.subproperty', string="Unit")
    claim_type_id = fields.Many2one('claim.type', string="Claim Type")
    claim_ids = fields.Many2many('claim.request', string="Repeat Requests",
                                 help="The maintenance requests that make up the recurring problem.")
    team_id = fields.Many2one('team.mainteance', string="Maintenance Team", tracking=True,
                              help="Team A or Team B, the same list used on properties, units and requests.")
    root_cause = fields.Text(string="Root Cause")
    corrective_action = fields.Text(string="Corrective Action", help="The fix for this case.")
    preventive_action = fields.Text(string="Preventive Action", help="What stops it from coming back.")
    responsible_id = fields.Many2one('res.users', string="Responsible", tracking=True)
    deadline = fields.Date(string="Deadline", tracking=True)
    evidence = fields.Char(string="Evidence", help="What proves the action was done; attach files in the chatter.")
    status = fields.Selection([('open', 'Open'), ('in_progress', 'In Progress'), ('closed', 'Closed')],
                              string="Status", default='open', required=True, tracking=True)
    closed_on = fields.Date(string="Closed On")
    effectiveness_check_date = fields.Date(string="Effectiveness Check Date", compute='_compute_check_date', store=True,
                                           help="90 days after closing: did the problem come back?")
    effectiveness_result = fields.Selection([('pending', 'Pending'), ('effective', 'Effective'), ('not_effective', 'Not Effective')],
                                            string="Effectiveness Result", default='pending', tracking=True)
    is_overdue = fields.Boolean(string="Overdue", compute='_compute_is_overdue', search='_search_is_overdue')

    @api.depends('closed_on')
    def _compute_check_date(self):
        for rec in self:
            rec.effectiveness_check_date = rec.closed_on + timedelta(days=90) if rec.closed_on else False

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_overdue = rec.status != 'closed' and bool(rec.deadline) and rec.deadline < today

    def _search_is_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        domain = [('status', '!=', 'closed'), ('deadline', '<', today)]
        return domain if positive else ['|', '|', ('status', '=', 'closed'), ('deadline', '=', False), ('deadline', '>=', today)]

    def write(self, vals):
        if vals.get('status') == 'closed':
            vals.setdefault('closed_on', fields.Date.context_today(self))
        return super().write(vals)


class ExecutiveAdminCase(models.Model):
    _name = 'nn.executive.admin.case'
    _description = 'Executive Admin Case'
    _inherit = ['nn.executive.register.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'deadline, id desc'

    subject = fields.Char(string="Subject", required=True, tracking=True)
    category = fields.Selection([('government', 'Government'), ('licence', 'Licence / Permit'), ('letter', 'Letter'),
                                 ('insurance', 'Insurance'), ('other', 'Other')], string="Category", default='other')
    responsible_id = fields.Many2one('res.users', string="Responsible", tracking=True)
    deadline = fields.Date(string="Deadline", tracking=True)
    status = fields.Selection([('open', 'Open'), ('in_progress', 'In Progress'), ('done', 'Done'), ('cancelled', 'Cancelled')],
                              string="Status", default='open', required=True, tracking=True)
    description = fields.Text(string="Details")
    is_overdue = fields.Boolean(string="Overdue", compute='_compute_is_overdue', search='_search_is_overdue')

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_overdue = rec.status in ('open', 'in_progress') and bool(rec.deadline) and rec.deadline < today

    def _search_is_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        domain = [('status', 'in', ('open', 'in_progress')), ('deadline', '<', today)]
        return domain if positive else ['|', '|', ('status', 'not in', ('open', 'in_progress')), ('deadline', '=', False), ('deadline', '>=', today)]


class ExecutiveProTransaction(models.Model):
    _name = 'nn.executive.pro.transaction'
    _description = 'PRO / Government Transaction'
    _inherit = ['nn.executive.register.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'due_date, id desc'

    transaction_type = fields.Selection([
        ('visa', 'Visa'), ('qid', 'QID'), ('cr_renewal', 'CR Renewal'), ('trade_licence', 'Trade Licence'),
        ('baladiya', 'Baladiya Contract Registration'), ('kahramaa', 'Kahramaa'), ('civil_defence', 'Civil Defence'),
        ('other', 'Other'),
    ], string="Type", required=True, default='other', tracking=True)
    entity = fields.Char(string="Entity", help="Government entity handling it.")
    employee_id = fields.Many2one('hr.employee', string="Employee")
    pro_id = fields.Many2one('res.users', string="PRO", tracking=True)
    officer = fields.Char(string="Officer", help="Contact at the government entity.")
    stage = fields.Selection([('requested', 'Requested'), ('submitted', 'Submitted'), ('under_process', 'Under Process'),
                              ('completed', 'Completed'), ('rejected', 'Rejected')],
                             string="Stage", default='requested', required=True, tracking=True)
    request_date = fields.Date(string="Request Date", default=fields.Date.context_today)
    submitted_date = fields.Date(string="Submitted Date")
    due_date = fields.Date(string="Due Date", tracking=True)
    completed_date = fields.Date(string="Completed Date")
    note = fields.Text(string="Notes")
    is_overdue = fields.Boolean(string="Overdue", compute='_compute_is_overdue', search='_search_is_overdue')
    age_days = fields.Integer(string="Days Open", compute='_compute_age_days')

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_overdue = rec.stage in ('requested', 'submitted', 'under_process') and bool(rec.due_date) and rec.due_date < today

    def _search_is_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        domain = [('stage', 'in', ('requested', 'submitted', 'under_process')), ('due_date', '<', today)]
        return domain if positive else ['|', '|', ('stage', 'not in', ('requested', 'submitted', 'under_process')), ('due_date', '=', False), ('due_date', '>=', today)]

    def _compute_age_days(self):
        today = fields.Date.context_today(self)
        for rec in self:
            end = rec.completed_date or today
            rec.age_days = (end - rec.request_date).days if rec.request_date else 0

    def write(self, vals):
        if vals.get('stage') == 'completed':
            vals.setdefault('completed_date', fields.Date.context_today(self))
        return super().write(vals)
