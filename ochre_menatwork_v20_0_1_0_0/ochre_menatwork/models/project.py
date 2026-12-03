import uuid
from dateutil.relativedelta import relativedelta

from markupsafe import Markup, escape
from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import param, require, is_director, inr
from .crm_lead import PROJECT_TYPES

STAGES = [
    ('wo', 'Work Order'),
    ('mobilise', 'Mobilisation'),
    ('design', 'Drawings and Approvals'),
    ('execution', 'Execution'),
    ('testing', 'Testing and Commissioning'),
    ('statutory', 'Statutory Approvals'),
    ('handover', 'Handover'),
    ('dlp', 'Defect Liability'),
    ('closed', 'Closed'),
]
STAGE_KEYS = [s[0] for s in STAGES]
STAGE_LABEL = dict(STAGES)

# who may move the project OUT of each stage
STAGE_OWNER = {
    'wo': (['group_projects_head'], 'Projects Head'),
    'mobilise': (['group_projects_user'], 'Projects (site engineer or head)'),
    'design': (['group_projects_head'], 'Projects Head'),
    'execution': (['group_projects_user'], 'Projects (site engineer or head)'),
    'testing': (['group_projects_user'], 'Projects (site engineer or head)'),
    'statutory': (['group_projects_head'], 'Projects Head'),
    'handover': (['group_projects_head'], 'Projects Head'),
    'dlp': (['group_accounts_head'], 'Accounts Head'),
}
# gates a Director cannot override
NO_OVERRIDE = {'statutory'}


class MwProject(models.Model):
    _name = 'mw.project'
    _description = 'MEP Project'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Project code', default='New', copy=False, readonly=True, tracking=True)
    title = fields.Char('Project', required=True, tracking=True)
    display_title = fields.Char(compute='_compute_display_title')
    partner_id = fields.Many2one('res.partner', 'Client', required=True, tracking=True)
    consultant_id = fields.Many2one('res.partner', 'MEP consultant / PMC')
    site_city = fields.Char('Site city')
    project_type = fields.Selection(PROJECT_TYPES, 'Project type')
    service_ids = fields.Many2many('mw.service', string='MEP scope')
    sale_order_id = fields.Many2one('sale.order', 'Contract (sales order)', readonly=True)
    project_id = fields.Many2one('project.project', 'Odoo project (tasks, timesheets)', readonly=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, required=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    stage = fields.Selection(STAGES, default='wo', required=True, tracking=True, group_expand='_expand_stages')
    stage_since = fields.Date('In this stage since', default=fields.Date.context_today)
    color = fields.Integer()

    wo_number = fields.Char('Work order / LOI no.', tracking=True)
    wo_date = fields.Date('Work order date')
    contract_value = fields.Monetary('Contract value (before GST)', tracking=True)
    project_manager_id = fields.Many2one('res.users', 'Project manager', tracking=True)
    site_engineer_id = fields.Many2one('res.users', 'Site engineer', tracking=True)
    start_date = fields.Date('Start date')
    planned_end = fields.Date('Planned completion', tracking=True)
    completion_date = fields.Date('Actual completion')
    dlp_months = fields.Integer('Defect liability (months)', default=12)
    dlp_end = fields.Date('DLP ends', compute='_compute_dlp_end', store=True, readonly=False)

    advance_pct = fields.Float('Mobilisation advance %', default=lambda s: param(s.env, 'advance_pct'))
    retention_pct = fields.Float('Retention %', default=lambda s: param(s.env, 'retention_pct'))
    tds_pct = fields.Float('TDS %', default=lambda s: param(s.env, 'tds_pct'))
    advance_bg_required = fields.Boolean('Advance against bank guarantee', default=True)

    needs_fire_noc = fields.Boolean('Fire NOC needed', compute='_compute_needs', store=True, readonly=False)
    needs_ceig = fields.Boolean('CEIG / Electrical Inspector approval needed',
                                help='HT work, transformer or DG above the limit needs the Chief Electrical Inspector approval')
    fire_noc_no = fields.Char('Fire NOC no.', tracking=True)
    fire_noc_date = fields.Date('Fire NOC date')
    fire_noc_applied = fields.Date('Fire NOC applied on')
    ceig_no = fields.Char('CEIG approval no.', tracking=True)
    ceig_date = fields.Date('CEIG approval date')
    completion_cert_no = fields.Char('Completion certificate no.', tracking=True)
    completion_cert_date = fields.Date('Completion certificate date')
    as_built_submitted = fields.Boolean('As-built drawings submitted')
    om_manual_submitted = fields.Boolean('O&M manuals and warranties handed over')
    training_done = fields.Boolean('Client operator training done')

    boq_line_ids = fields.One2many('mw.boq.line', 'project_id', 'BOQ')
    submittal_ids = fields.One2many('mw.submittal', 'project_id', 'Drawings and submittals')
    material_line_ids = fields.One2many('mw.material.line', 'project_id', 'Materials')
    check_line_ids = fields.One2many('mw.check.line', 'project_id', 'Checklists')
    readiness_line_ids = fields.One2many('mw.check.line', 'project_id', domain=[('kind', '=', 'readiness')])
    testing_line_ids = fields.One2many('mw.check.line', 'project_id', domain=[('kind', '=', 'testing')])
    handover_line_ids = fields.One2many('mw.check.line', 'project_id', domain=[('kind', '=', 'handover')])
    site_log_ids = fields.One2many('mw.site.log', 'project_id', 'Daily site log')
    hindrance_ids = fields.One2many('mw.hindrance', 'project_id', 'Hindrances')
    ra_bill_ids = fields.One2many('mw.ra.bill', 'project_id', 'RA bills')
    expense_ids = fields.One2many('mw.site.expense', 'project_id', 'Site expenses')
    guarantee_ids = fields.One2many('mw.guarantee', 'project_id', 'Bank guarantees')
    payment_ids = fields.One2many('account.payment', 'mw_project_id', 'Receipts')
    purchase_ids = fields.One2many('purchase.order', 'mw_project_id', 'Purchase orders')
    asset_ids = fields.One2many('mw.asset', 'project_id', 'Installed assets')

    override_count = fields.Integer('Gate overrides', readonly=True, copy=False)
    track_url = fields.Char('Client tracking link', compute='_compute_track_url')
    access_token = fields.Char(copy=False, default=lambda s: uuid.uuid4().hex, groups='base.group_user')

    # live figures
    blocker = fields.Text('What is stopping the next stage', compute='_compute_blocker', compute_sudo=True)
    is_blocked = fields.Boolean(compute='_compute_blocker', compute_sudo=True, search='_search_is_blocked')
    next_stage_label = fields.Char(compute='_compute_blocker', compute_sudo=True)
    delay_days = fields.Integer('Days late', compute='_compute_delay', compute_sudo=True, search='_search_delay')
    days_in_stage = fields.Integer(compute='_compute_delay', compute_sudo=True)
    executed_value = fields.Monetary('Work certified to date', compute='_compute_money', compute_sudo=True)
    progress_pct = fields.Float('Progress %', compute='_compute_money', compute_sudo=True)
    uncertified_value = fields.Monetary('Submitted, not certified', compute='_compute_money', compute_sudo=True)
    certified_not_invoiced = fields.Monetary('Certified, not invoiced', compute='_compute_money', compute_sudo=True)
    receivable = fields.Monetary('Due from client (net)', compute='_compute_money', compute_sudo=True)
    received_value = fields.Monetary('Received against bills', compute='_compute_money', compute_sudo=True)
    retention_held = fields.Monetary('Retention held by client', compute='_compute_money', compute_sudo=True)
    advance_amount = fields.Monetary('Advance due', compute='_compute_money', compute_sudo=True)
    advance_received = fields.Monetary('Advance received', compute='_compute_money', compute_sudo=True)
    advance_balance = fields.Monetary('Advance still to recover', compute='_compute_money', compute_sudo=True)
    budget_cost = fields.Monetary('Budgeted cost', compute='_compute_money', compute_sudo=True)
    cost_booked = fields.Monetary('Cost booked (POs + site expenses)', compute='_compute_money', compute_sudo=True)
    projected_margin_pct = fields.Float('Margin at tender %', compute='_compute_money', compute_sudo=True)
    forecast_cost = fields.Monetary('Forecast cost at completion', compute='_compute_money', compute_sudo=True)
    margin_pct = fields.Float('Forecast margin %', compute='_compute_money', compute_sudo=True)
    pending_drawings = fields.Integer('Drawings with consultant', compute='_compute_counts', compute_sudo=True)
    open_hindrances = fields.Integer('Open hindrances', compute='_compute_counts', compute_sudo=True)
    late_materials = fields.Integer('Materials late', compute='_compute_counts', compute_sudo=True)
    ra_count = fields.Integer(compute='_compute_counts', compute_sudo=True)
    po_count = fields.Integer(compute='_compute_counts', compute_sudo=True)
    asset_count = fields.Integer(compute='_compute_counts', compute_sudo=True)

    def _expand_stages(self, states, domain):
        return STAGE_KEYS

    @api.depends('name', 'title')
    def _compute_display_title(self):
        for p in self:
            p.display_title = '%s %s' % (p.name or '', p.title or '')

    @api.depends('name', 'title')
    def _compute_display_name(self):
        for p in self:
            p.display_name = '%s %s' % (p.name or '', p.title or '')

    @api.depends('completion_date', 'dlp_months')
    def _compute_dlp_end(self):
        for p in self:
            p.dlp_end = p.completion_date + relativedelta(months=p.dlp_months) if p.completion_date else False

    @api.depends('service_ids')
    def _compute_needs(self):
        for p in self:
            p.needs_fire_noc = 'FIRE' in p.service_ids.mapped('code')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mw.project') or 'New'
        projects = super().create(vals_list)
        for p in projects:
            p._ensure_odoo_project()
            p._load_checklists()
        return projects

    def _ensure_odoo_project(self):
        for p in self.filtered(lambda x: not x.project_id):
            proj = self.env['project.project'].sudo().create({
                'name': '%s %s' % (p.name, p.title),
                'partner_id': p.partner_id.id,
                'user_id': p.project_manager_id.id or False,
                'allow_timesheets': True,
            })
            for s in p.service_ids:
                self.env['project.task'].sudo().create({
                    'name': '%s works' % s.name, 'project_id': proj.id,
                    'user_ids': [(6, 0, p.site_engineer_id.ids)] if p.site_engineer_id else False,
                })
            p.project_id = proj.id

    def _load_checklists(self):
        Tmpl = self.env['mw.check.template']
        for p in self:
            have = set((l.kind, l.template_id.id) for l in p.check_line_ids)
            rows = []
            for t in Tmpl.search(['|', ('service_id', '=', False), ('service_id', 'in', p.service_ids.ids)]):
                if (t.kind, t.id) in have:
                    continue
                limit = t.limit or {'earth': param(self.env, 'earth_max_ohm'),
                                    'ir': param(self.env, 'ir_min_mohm')}.get(t.test_type, 0.0)
                rows.append({'project_id': p.id, 'template_id': t.id, 'kind': t.kind, 'name': t.name,
                             'service_id': t.service_id.id, 'test_type': t.test_type, 'limit': limit,
                             'sequence': t.sequence})
            if rows:
                self.env['mw.check.line'].create(rows)

    @api.model
    def _create_from_order(self, so):
        boq = []
        for l in so.order_line.filtered(lambda x: not x.display_type and x.product_id):
            boq.append((0, 0, {
                'sequence': l.sequence, 'product_id': l.product_id.id, 'name': l.name or l.product_id.name,
                'service_id': l.product_id.mw_service_id.id, 'qty': l.product_uom_qty,
                'uom_id': l.product_uom_id.id, 'rate': l.price_unit, 'cost_rate': l.mw_cost_rate,
                'sale_line_id': l.id,
            }))
        project = self.create({
            'title': (so.opportunity_id.name or so.client_order_ref or so.name),
            'partner_id': so.partner_id.id,
            'consultant_id': so.mw_consultant_id.id,
            'site_city': so.mw_site_city,
            'project_type': so.mw_project_type,
            'service_ids': [(6, 0, so.mw_service_ids.ids or so.order_line.mapped('product_id.mw_service_id').ids)],
            'sale_order_id': so.id,
            'contract_value': so.amount_untaxed,
            'boq_line_ids': boq,
            'wo_number': so.client_order_ref,
        })
        project._load_materials()
        project.message_post(body='Project opened from contract %s.' % so.name)
        return project

    def _load_materials(self):
        for p in self:
            existing = p.material_line_ids.mapped('product_id')
            rows = []
            for b in p.boq_line_ids.filtered(lambda x: x.product_id.type == 'consu' and x.product_id not in existing):
                seller = b.product_id.seller_ids[:1]
                rows.append({'project_id': p.id, 'product_id': b.product_id.id, 'qty': b.qty,
                             'boq_line_id': b.id, 'long_lead': b.product_id.mw_long_lead,
                             'vendor_id': seller.partner_id.id if seller else False,
                             'price_unit': seller.price if seller else b.cost_rate})
            if rows:
                self.env['mw.material.line'].create(rows)

    # ------------------------------------------------------------------ figures

    def _receipts(self, kind):
        return self.payment_ids.filtered(lambda x: x.mw_receipt_type == kind and x.state in ('paid', 'reconciled'))

    @api.depends('boq_line_ids.executed_value', 'ra_bill_ids.state', 'payment_ids.state', 'contract_value',
                 'purchase_ids.state', 'expense_ids.state')
    def _compute_money(self):
        for p in self:
            bills = p.ra_bill_ids
            certified = bills.filtered(lambda b: b.state in ('certified', 'invoiced', 'paid'))
            p.executed_value = sum(certified.mapped('certified_amount'))
            p.progress_pct = p.executed_value / p.contract_value * 100.0 if p.contract_value else 0.0
            p.uncertified_value = sum(bills.filtered(lambda b: b.state == 'submitted').mapped('gross_amount'))
            p.certified_not_invoiced = sum(bills.filtered(lambda b: b.state == 'certified').mapped('certified_amount'))
            p.receivable = sum(bills.filtered(lambda b: b.state == 'invoiced').mapped('balance_due'))
            p.received_value = sum(bills.mapped('received_amount'))
            released = sum(p._receipts('retention').mapped('amount'))
            p.retention_held = max(0.0, sum(certified.mapped('retention_amount')) - released)
            p.advance_amount = p.contract_value * (p.advance_pct or 0.0) / 100.0
            p.advance_received = sum(p._receipts('advance').mapped('amount'))
            p.advance_balance = max(0.0, p.advance_received - sum(certified.mapped('advance_recovery')))
            p.budget_cost = sum(l.qty * l.cost_rate for l in p.boq_line_ids)
            pos = p.purchase_ids.filtered(lambda o: o.state == 'purchase')
            po_cost = sum(pos.mapped('amount_untaxed'))
            labour_po = sum(pos.order_line.filtered(lambda l: l.product_id.type == 'service').mapped('price_subtotal'))
            exp = sum(p.expense_ids.filtered(lambda e: e.state == 'approved').mapped('amount'))
            p.cost_booked = po_cost + exp
            open_mat = sum(m.qty * m.price_unit for m in p.material_line_ids
                           if not (m.purchase_line_id and m.purchase_line_id.order_id.state == 'purchase'))
            labour_budget = p.budget_cost * param(self.env, 'labour_share_pct') / 100.0
            p.forecast_cost = p.cost_booked + open_mat + max(0.0, labour_budget - labour_po)
            p.projected_margin_pct = ((p.contract_value - p.budget_cost) / p.contract_value * 100.0) if p.contract_value else 0.0
            p.margin_pct = ((p.contract_value - p.forecast_cost) / p.contract_value * 100.0) if p.contract_value else 0.0

    def _compute_counts(self):
        today = fields.Date.context_today(self)
        for p in self:
            p.pending_drawings = len(p.submittal_ids.filtered(lambda s: s.state in ('submitted', 'comments')))
            p.open_hindrances = len(p.hindrance_ids.filtered(lambda h: h.state == 'open'))
            p.late_materials = len(p.material_line_ids.filtered('is_late'))
            p.ra_count = len(p.ra_bill_ids)
            p.po_count = len(p.purchase_ids)
            p.asset_count = len(p.asset_ids)

    def _compute_delay(self):
        today = fields.Date.context_today(self)
        for p in self:
            if not p.planned_end:
                p.delay_days = 0
            else:
                end = p.completion_date or today
                p.delay_days = max(0, (end - p.planned_end).days)
            p.days_in_stage = (today - p.stage_since).days if p.stage_since else 0

    def _search_delay(self, operator, value):
        value = value or 0
        recs = self.search([])
        if operator == '>':
            ids = recs.filtered(lambda p: p.delay_days > value).ids
        elif operator == '>=':
            ids = recs.filtered(lambda p: p.delay_days >= value).ids
        elif operator == '=':
            ids = recs.filtered(lambda p: p.delay_days == value).ids
        else:
            ids = recs.filtered(lambda p: p.delay_days > 0).ids
        return [('id', 'in', ids)]

    # ------------------------------------------------------------------ gates

    def _next_stage(self):
        i = STAGE_KEYS.index(self.stage)
        return STAGE_KEYS[i + 1] if i + 1 < len(STAGE_KEYS) else False

    def _gate_points(self):
        """Open points that stop the move out of the current stage."""
        self.ensure_one()
        p, pts = self.sudo(), []
        today = fields.Date.context_today(self)
        if p.stage == 'wo':
            if not p.wo_number or not p.wo_date:
                pts.append('Work order or LOI number and date not entered')
            if not p.boq_line_ids:
                pts.append('BOQ is empty')
            if not p.project_manager_id or not p.site_engineer_id:
                pts.append('Project manager and site engineer not assigned')
        elif p.stage == 'mobilise':
            if p.advance_pct and p.advance_received + 1 < p.advance_amount:
                pts.append('Mobilisation advance not received: %s of %s' % (inr(p.advance_received), inr(p.advance_amount)))
            if p.advance_pct and p.advance_bg_required and not p.guarantee_ids.filtered(
                    lambda g: g.kind == 'advance' and g.state == 'submitted'):
                pts.append('Advance bank guarantee not submitted to client')
        elif p.stage == 'design':
            for s in p.submittal_ids.filtered(lambda s: s.kind in ('shop', 'material') and s.state != 'approved'):
                pts.append('%s %s R%s not approved (%s)' % (
                    dict(s._fields['kind'].selection)[s.kind], s.name, s.revision, dict(s._fields['state'].selection)[s.state]))
            if not p.submittal_ids.filtered(lambda s: s.kind == 'shop'):
                pts.append('No shop drawing registered')
            for c in p.readiness_line_ids.filtered(lambda c: not c.done):
                pts.append('Site readiness: %s' % c.name)
            for m in p.material_line_ids.filtered(lambda m: m.long_lead and not m.purchase_line_id):
                pts.append('Long-lead item not on order: %s' % m.product_id.display_name)
        elif p.stage == 'execution':
            need = param(self.env, 'exec_pct_for_testing')
            if p.progress_pct < need:
                pts.append('Work certified %.1f%% of contract, %.0f%% needed before testing' % (p.progress_pct, need))
            for h in p.hindrance_ids.filtered(lambda h: h.state == 'open' and h.severity == 'critical'):
                pts.append('Critical hindrance open: %s' % h.name)
            for m in p.material_line_ids.filtered(lambda m: m.received_qty < m.qty):
                if m.long_lead:
                    pts.append('Long-lead item not received: %s' % m.product_id.display_name)
        elif p.stage == 'testing':
            for c in p.testing_line_ids.filtered(lambda c: c.result != 'pass'):
                pts.append('Test %s: %s' % ('failed' if c.result == 'fail' else 'pending', c.name))
            if not p.testing_line_ids:
                pts.append('No tests recorded')
        elif p.stage == 'statutory':
            if p.needs_fire_noc and not (p.fire_noc_no and p.fire_noc_date):
                pts.append('Fire NOC from the Fire Department not received%s' % (
                    ' (applied %s)' % p.fire_noc_applied.strftime('%d %b %Y') if p.fire_noc_applied else ''))
            if p.needs_ceig and not (p.ceig_no and p.ceig_date):
                pts.append('CEIG (Electrical Inspector) approval not received')
        elif p.stage == 'handover':
            if not (p.completion_cert_no and p.completion_cert_date):
                pts.append('Completion certificate from client not entered')
            if not p.as_built_submitted:
                pts.append('As-built drawings not submitted')
            if not p.om_manual_submitted:
                pts.append('O&M manuals and warranty cards not handed over')
            for c in p.handover_line_ids.filtered(lambda c: not c.done):
                pts.append('Handover: %s' % c.name)
        elif p.stage == 'dlp':
            if not p.dlp_end or p.dlp_end > today:
                pts.append('Defect liability period runs till %s' % (p.dlp_end.strftime('%d %b %Y') if p.dlp_end else 'not set'))
            if p.retention_held > 1:
                pts.append('Retention %s not yet released by client' % inr(p.retention_held))
            for g in p.guarantee_ids.filtered(lambda g: g.state == 'submitted'):
                pts.append('Bank guarantee %s (%s) not returned' % (g.number or '', inr(g.amount)))
            for t in self.env['mw.ticket'].sudo().search([('project_id', '=', p.id), ('state', 'not in', ('resolved', 'closed'))]):
                pts.append('Service ticket %s open' % t.name)
        return pts

    def _compute_blocker(self):
        for p in self:
            nxt = p._next_stage() if p.stage else False
            p.next_stage_label = STAGE_LABEL.get(nxt, '')
            pts = p._gate_points() if nxt else []
            p.blocker = '\n'.join('- ' + x for x in pts) if pts else False
            # progress and the running DLP are normal waits, not a block
            hard = [x for x in pts if not x.startswith(('Work certified', 'Defect liability period runs'))]
            p.is_blocked = bool(hard)

    def _search_is_blocked(self, operator, value):
        blocked = self.search([('stage', '!=', 'closed')]).filtered('is_blocked').ids
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        return [('id', 'in' if positive else 'not in', blocked)]

    def _check_owner(self):
        groups, label = STAGE_OWNER[self.stage]
        require(self.env, groups, '%s can move a project out of %s.' % (label, STAGE_LABEL[self.stage]))

    def action_next_stage(self):
        for p in self:
            nxt = p._next_stage()
            if not nxt:
                raise UserError('The project is already closed.')
            p._check_owner()
            pts = p._gate_points()
            if pts:
                raise UserError('%s cannot move to %s yet. Open points:\n\n%s' % (
                    p.name, STAGE_LABEL[nxt], '\n'.join('- ' + x for x in pts)))
            p._advance()
        return True

    def _advance(self, override_reason=None):
        self.ensure_one()
        nxt = self._next_stage()
        today = fields.Date.context_today(self)
        vals = {'stage': nxt, 'stage_since': today}
        if nxt == 'execution' and not self.start_date:
            vals['start_date'] = today
        if nxt == 'dlp':
            vals['completion_date'] = self.completion_cert_date or today
        self.write(vals)
        if nxt == 'dlp':
            self._create_assets()
        msg = Markup('Moved to <b>%s</b>') % STAGE_LABEL[nxt]
        if override_reason:
            msg += Markup(' by Director override. Reason: %s') % override_reason
        self.message_post(body=msg)

    def action_open_override(self):
        self.ensure_one()
        if not is_director(self.env):
            raise UserError('Only a Director can override a gate.')
        if self.stage in NO_OVERRIDE:
            raise UserError('Statutory approvals (Fire NOC, CEIG) cannot be overridden. Handover waits for the approval.')
        return {'type': 'ir.actions.act_window', 'res_model': 'mw.gate.override', 'view_mode': 'form',
                'target': 'new', 'context': {'default_project_id': self.id}}

    def _create_assets(self):
        Asset = self.env['mw.asset'].sudo()
        for p in self:
            if p.asset_ids:
                continue
            start = p.completion_date or fields.Date.context_today(self)
            for b in p.boq_line_ids.filtered(lambda x: x.product_id.mw_is_asset):
                count = int(b.qty) if b.qty <= 12 else 1
                for i in range(max(1, count)):
                    tmpl = b.product_id
                    Asset.create({
                        'name': '%s%s' % (tmpl.name, ' #%d' % (i + 1) if count > 1 else (' (%d nos)' % b.qty if b.qty > 1 else '')),
                        'project_id': p.id, 'partner_id': p.partner_id.id, 'product_id': tmpl.id,
                        'service_id': tmpl.mw_service_id.id, 'installed_on': start,
                        'warranty_end': start + relativedelta(months=tmpl.mw_warranty_months or 12),
                        'service_interval': tmpl.mw_service_months,
                        'next_service_due': start + relativedelta(months=tmpl.mw_service_months) if tmpl.mw_service_months else False,
                        'tag': '%s-%s-%03d' % (p.name.split('/')[-1], tmpl.default_code or 'AST', i + 1),
                    })

    # ------------------------------------------------------------------ actions

    def action_create_rfqs(self):
        self.ensure_one()
        return self.material_line_ids.filtered(lambda m: not m.purchase_line_id).action_create_rfq()

    def action_open_receipt(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mw.receipt.wizard', 'view_mode': 'form',
                'target': 'new', 'context': {'default_project_id': self.id, 'default_receipt_type': 'advance'
                                             if self.stage in ('wo', 'mobilise') else 'retention'}}

    def action_new_ra_bill(self):
        self.ensure_one()
        bill = self.env['mw.ra.bill'].create({'project_id': self.id})
        bill.action_fill_lines()
        return {'type': 'ir.actions.act_window', 'res_model': 'mw.ra.bill', 'res_id': bill.id, 'view_mode': 'form'}

    def _related_action(self, model, field='project_id', name=None):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': model, 'name': name or self.name,
                'view_mode': 'list,form', 'domain': [(field, '=', self.id)],
                'context': {'default_%s' % field: self.id}}

    def action_view_ra(self):
        return self._related_action('mw.ra.bill', name='RA bills')

    def action_view_po(self):
        return self._related_action('purchase.order', 'mw_project_id', 'Purchase orders')

    def action_view_assets(self):
        return self._related_action('mw.asset', name='Installed assets')

    def action_view_tasks(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'project.task', 'name': 'Tasks',
                'view_mode': 'list,form', 'domain': [('project_id', '=', self.project_id.id)]}

    def action_print_readiness_letter(self):
        return self.env.ref('ochre_menatwork.action_report_readiness').report_action(self)

    def _compute_track_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for p in self:
            p.track_url = '%s/mw/track/%s' % (base, p.sudo().access_token) if p.id else False

    def get_track_url(self):
        self.ensure_one()
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        return '%s/mw/track/%s' % (base, self.sudo().access_token)
