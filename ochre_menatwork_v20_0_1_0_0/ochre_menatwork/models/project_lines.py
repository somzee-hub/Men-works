from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import param, require, is_director


class MwBoqLine(models.Model):
    _name = 'mw.boq.line'
    _description = 'BOQ Line'
    _order = 'project_id, sequence, id'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    service_id = fields.Many2one('mw.service', 'Service')
    product_id = fields.Many2one('product.product', 'Item')
    name = fields.Char('Description', required=True)
    uom_id = fields.Many2one('uom.uom', 'Unit')
    qty = fields.Float('BOQ qty', digits='Product Unit')
    rate = fields.Float('Rate', digits='Product Price')
    cost_rate = fields.Float('Cost rate', digits='Product Price')
    amount = fields.Monetary('Amount', compute='_compute_amount', store=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    sale_line_id = fields.Many2one('sale.order.line', readonly=True)
    bill_line_ids = fields.One2many('mw.ra.bill.line', 'boq_line_id')
    billed_qty = fields.Float('Billed qty', compute='_compute_exec', compute_sudo=True, digits='Product Unit')
    executed_qty = fields.Float('Certified qty', compute='_compute_exec', compute_sudo=True, digits='Product Unit')
    executed_value = fields.Monetary('Certified value', compute='_compute_exec', compute_sudo=True)
    balance_qty = fields.Float('Balance qty', compute='_compute_exec', compute_sudo=True, digits='Product Unit')
    exec_pct = fields.Float('Done %', compute='_compute_exec', compute_sudo=True)

    @api.depends('qty', 'rate')
    def _compute_amount(self):
        for l in self:
            l.amount = l.qty * l.rate

    @api.depends('bill_line_ids.this_qty', 'bill_line_ids.certified_qty', 'bill_line_ids.bill_id.state')
    def _compute_exec(self):
        for l in self:
            billed = l.bill_line_ids.filtered(lambda b: b.bill_id.state != 'draft')
            cert = l.bill_line_ids.filtered(lambda b: b.bill_id.state in ('certified', 'invoiced', 'paid'))
            l.billed_qty = sum(billed.mapped('this_qty'))
            l.executed_qty = sum(cert.mapped('certified_qty'))
            l.executed_value = l.executed_qty * l.rate
            l.balance_qty = l.qty - l.executed_qty
            l.exec_pct = l.executed_qty / l.qty * 100.0 if l.qty else 0.0

    @api.onchange('product_id')
    def _onchange_product(self):
        if self.product_id:
            self.name = self.product_id.display_name
            self.uom_id = self.product_id.uom_id
            self.rate = self.product_id.list_price
            self.cost_rate = self.product_id.standard_price
            self.service_id = self.product_id.mw_service_id


class MwSubmittal(models.Model):
    _name = 'mw.submittal'
    _description = 'Drawing / Submittal'
    _inherit = ['mail.thread']
    _order = 'project_id, id'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    name = fields.Char('Title', required=True)
    drawing_no = fields.Char('Drawing / document no.')
    service_id = fields.Many2one('mw.service', 'Service')
    kind = fields.Selection([('shop', 'Shop drawing'), ('material', 'Material / make approval'),
                             ('method', 'Method statement'), ('as_built', 'As-built drawing')],
                            default='shop', required=True)
    make = fields.Char('Make and model offered')
    revision = fields.Integer('Rev', default=0, tracking=True)
    state = fields.Selection([('draft', 'In preparation'), ('submitted', 'With consultant'),
                              ('comments', 'Returned with comments'), ('approved', 'Approved'),
                              ('rejected', 'Rejected')], default='draft', tracking=True)
    submitted_on = fields.Date('Submitted on', tracking=True)
    approved_on = fields.Date('Approved on')
    consultant_remarks = fields.Text('Consultant remarks')
    file = fields.Binary('File', attachment=True)
    file_name = fields.Char()
    days_with_consultant = fields.Integer('Days with consultant', compute='_compute_days', compute_sudo=True)
    is_late = fields.Boolean('Late', compute='_compute_days', compute_sudo=True, search='_search_late')

    def _compute_days(self):
        today = fields.Date.context_today(self)
        sla = param(self.env, 'drawing_sla_days')
        for s in self:
            s.days_with_consultant = (today - s.submitted_on).days if s.state == 'submitted' and s.submitted_on else 0
            s.is_late = s.days_with_consultant > sla

    def _search_late(self, operator, value):
        ids = self.search([('state', '=', 'submitted')]).filtered('is_late').ids
        return [('id', 'in' if bool(value) == (operator == '=') else 'not in', ids)]

    def action_submit(self):
        require(self.env, ['group_design_user', 'group_projects_head'], 'Design submits drawings to the consultant.')
        for s in self:
            if s.state == 'comments':
                s.revision += 1
            s.write({'state': 'submitted', 'submitted_on': fields.Date.context_today(self)})

    def action_approve(self):
        require(self.env, ['group_design_head'], 'Only the Design Head records a consultant approval.')
        for s in self:
            if s.state != 'submitted':
                raise UserError('%s is not with the consultant.' % s.name)
            s.write({'state': 'approved', 'approved_on': fields.Date.context_today(self)})

    def action_comments(self):
        require(self.env, ['group_design_user'], 'Design records consultant comments.')
        self.write({'state': 'comments'})

    def action_reject(self):
        require(self.env, ['group_design_head'], 'Only the Design Head records a rejection.')
        self.write({'state': 'rejected'})


class MwMaterialLine(models.Model):
    _name = 'mw.material.line'
    _description = 'Project Material Requirement'
    _order = 'project_id, long_lead desc, need_by, id'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    boq_line_id = fields.Many2one('mw.boq.line', 'BOQ line', ondelete='set null')
    product_id = fields.Many2one('product.product', 'Material', required=True)
    qty = fields.Float('Required', digits='Product Unit')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    long_lead = fields.Boolean('Long lead')
    need_by = fields.Date('Needed at site by')
    vendor_id = fields.Many2one('res.partner', 'Vendor')
    price_unit = fields.Float('Expected rate', digits='Product Price')
    purchase_line_id = fields.Many2one('purchase.order.line', 'PO line', readonly=True, copy=False)
    purchase_id = fields.Many2one(related='purchase_line_id.order_id', string='PO')
    ordered_qty = fields.Float('Ordered', compute='_compute_po', compute_sudo=True, digits='Product Unit')
    received_qty = fields.Float('Received', compute='_compute_po', compute_sudo=True, digits='Product Unit')
    expected_date = fields.Datetime('Vendor promised', related='purchase_line_id.date_planned')
    is_late = fields.Boolean('Late', compute='_compute_po', compute_sudo=True)
    status = fields.Selection([('to_order', 'To order'), ('rfq', 'RFQ out'), ('ordered', 'On order'),
                               ('partial', 'Part received'), ('received', 'Received')], compute='_compute_po', compute_sudo=True)

    @api.depends('purchase_line_id.qty_received', 'purchase_line_id.order_id.state', 'need_by')
    def _compute_po(self):
        today = fields.Date.context_today(self)
        for m in self:
            pl = m.purchase_line_id
            confirmed = pl and pl.order_id.state == 'purchase'
            m.ordered_qty = pl.product_qty if confirmed else 0.0
            m.received_qty = pl.qty_received if pl else 0.0
            if not pl:
                m.status = 'to_order'
            elif not confirmed:
                m.status = 'rfq'
            elif m.received_qty >= m.qty:
                m.status = 'received'
            elif m.received_qty:
                m.status = 'partial'
            else:
                m.status = 'ordered'
            promised = pl.date_planned.date() if pl and pl.date_planned else False
            m.is_late = bool(m.need_by and m.received_qty < m.qty and (
                m.need_by < today or (promised and promised > m.need_by)))

    def action_create_rfq(self):
        require(self.env, ['group_purchase_user'], 'Only Purchase raises RFQs.')
        todo = self.filtered(lambda m: not m.purchase_line_id)
        if not todo:
            raise UserError('Every selected material is already on an RFQ or PO.')
        missing = todo.filtered(lambda m: not m.vendor_id)
        if missing:
            raise UserError('Set a vendor on: %s' % ', '.join(missing.mapped('product_id.display_name')))
        groups = defaultdict(lambda: self.env['mw.material.line'])
        for m in todo:
            groups[(m.project_id.id, m.vendor_id.id)] |= m
        orders = self.env['purchase.order']
        for (pid, vid), lines in groups.items():
            project = self.env['mw.project'].browse(pid)
            po = self.env['purchase.order'].create({
                'partner_id': vid, 'mw_project_id': pid, 'origin': project.name,
                'order_line': [(0, 0, {
                    'product_id': m.product_id.id, 'product_qty': m.qty, 'price_unit': m.price_unit,
                    'date_planned': fields.Datetime.to_datetime(m.need_by) if m.need_by else fields.Datetime.now(),
                }) for m in lines],
            })
            for m, pl in zip(lines, po.order_line):
                m.purchase_line_id = pl.id
            orders |= po
        if len(orders) == 1:
            return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'res_id': orders.id, 'view_mode': 'form'}
        return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'view_mode': 'list,form',
                'domain': [('id', 'in', orders.ids)], 'name': 'RFQs created'}


class MwCheckLine(models.Model):
    _name = 'mw.check.line'
    _description = 'Checklist / Test Line'
    _order = 'project_id, kind, sequence, id'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    template_id = fields.Many2one('mw.check.template')
    kind = fields.Selection([('readiness', 'Site readiness'), ('testing', 'Testing and commissioning'),
                             ('handover', 'Handover')], required=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    service_id = fields.Many2one('mw.service', 'Service')
    test_type = fields.Selection(related='template_id.test_type', store=True, readonly=False)
    limit = fields.Float('Limit')
    reading = fields.Float('Reading')
    tested = fields.Boolean('Reading taken')
    done = fields.Boolean('Done')
    done_by = fields.Many2one('res.users', readonly=True)
    done_on = fields.Date(readonly=True)
    location = fields.Char('Location / equipment')
    witness = fields.Char('Witnessed by (client / PMC)')
    remarks = fields.Char()
    result = fields.Selection([('pending', 'Pending'), ('pass', 'Pass'), ('fail', 'Fail')],
                              compute='_compute_result', store=True)

    @api.depends('test_type', 'reading', 'tested', 'limit', 'done')
    def _compute_result(self):
        for c in self:
            t = c.test_type or 'none'
            if t == 'none':
                c.result = 'pass' if c.done else 'pending'
            elif not c.tested:
                c.result = 'pending'
            elif t in ('earth', 'temp'):
                c.result = 'pass' if c.reading <= c.limit else 'fail'
            else:
                c.result = 'pass' if c.reading >= c.limit else 'fail'

    def write(self, vals):
        if 'reading' in vals and 'tested' not in vals:
            vals['tested'] = True
        if vals.get('done') or vals.get('tested') or 'reading' in vals:
            vals.setdefault('done_by', self.env.uid)
            vals.setdefault('done_on', fields.Date.context_today(self))
        res = super().write(vals)
        if 'reading' in vals:
            for c in self.filtered(lambda x: x.test_type and x.test_type != 'none'):
                if not c.done and c.result == 'pass':
                    super(MwCheckLine, c).write({'done': True})
        return res


class MwSiteLog(models.Model):
    _name = 'mw.site.log'
    _description = 'Daily Site Log'
    _order = 'date desc, id desc'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    user_id = fields.Many2one('res.users', 'Site engineer', default=lambda s: s.env.user)
    manpower_own = fields.Integer('Own staff')
    manpower_sub = fields.Integer('Subcontract labour')
    subcontractor_id = fields.Many2one('res.partner', 'Labour contractor')
    work_done = fields.Text('Work done today')
    hindrance_note = fields.Text('Hindrance / front not available')
    photo = fields.Image('Site photo', max_width=1280, max_height=1280)


class MwHindrance(models.Model):
    _name = 'mw.hindrance'
    _description = 'Hindrance Register'
    _inherit = ['mail.thread']
    _order = 'state, severity, raised_on'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    name = fields.Char('Hindrance', required=True)
    severity = fields.Selection([('critical', 'Critical, work stopped'), ('major', 'Major'), ('minor', 'Minor')],
                                default='major', required=True)
    responsible = fields.Selection([('client', 'Client'), ('civil', 'Civil contractor'), ('consultant', 'Consultant'),
                                    ('vendor', 'Vendor'), ('own', 'Our side')], default='civil', required=True)
    raised_on = fields.Date(default=fields.Date.context_today)
    closed_on = fields.Date()
    state = fields.Selection([('open', 'Open'), ('closed', 'Closed')], default='open', tracking=True)
    wasted_cost = fields.Monetary('Idle cost / wasted visit')
    currency_id = fields.Many2one(related='project_id.currency_id')
    letter_sent = fields.Boolean('Hindrance letter sent to client')
    days_open = fields.Integer(compute='_compute_days', compute_sudo=True)

    def _compute_days(self):
        today = fields.Date.context_today(self)
        for h in self:
            end = h.closed_on or today
            h.days_open = (end - h.raised_on).days if h.raised_on else 0

    def action_close(self):
        require(self.env, ['group_projects_user'], 'Projects closes hindrances.')
        self.write({'state': 'closed', 'closed_on': fields.Date.context_today(self)})


class MwSiteExpense(models.Model):
    _name = 'mw.site.expense'
    _description = 'Site Expense'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    name = fields.Char('Description', required=True)
    date = fields.Date(default=fields.Date.context_today)
    user_id = fields.Many2one('res.users', 'Raised by', default=lambda s: s.env.user, readonly=True)
    category = fields.Selection([('travel', 'Travel'), ('local', 'Local purchase'), ('labour', 'Labour advance'),
                                 ('stay', 'Food and stay'), ('transport', 'Material transport'),
                                 ('idle', 'Wasted visit / idle labour')], default='local', required=True)
    amount = fields.Monetary(required=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Waiting approval'), ('approved', 'Approved'),
                              ('rejected', 'Rejected')], default='draft', tracking=True)
    approved_by = fields.Many2one('res.users', readonly=True)
    bill_image = fields.Image('Bill photo', max_width=1280, max_height=1280)

    def action_submit(self):
        self.write({'state': 'submitted'})

    def action_approve(self):
        require(self.env, ['group_projects_head'], 'Only the Projects Head or a Director approves site expenses.')
        limit = param(self.env, 'expense_director_limit')
        for e in self:
            if e.state != 'submitted':
                raise UserError('Submit the expense first.')
            if e.user_id == self.env.user and not self.env.su:
                raise UserError('You raised this expense. Someone else must approve it.')
            if e.amount > limit and not is_director(self.env):
                raise UserError('Expenses above ₹%s need a Director.' % '{:,.0f}'.format(limit))
            e.write({'state': 'approved', 'approved_by': self.env.uid})

    def action_reject(self):
        require(self.env, ['group_projects_head'], 'Only the Projects Head or a Director rejects site expenses.')
        self.write({'state': 'rejected'})


class MwGuarantee(models.Model):
    _name = 'mw.guarantee'
    _description = 'Bank Guarantee'
    _inherit = ['mail.thread']
    _order = 'expiry_date'

    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='project_id.partner_id', string='Client', store=True)
    kind = fields.Selection([('advance', 'Advance BG'), ('performance', 'Performance BG'),
                             ('retention', 'BG in lieu of retention'), ('security', 'Security deposit')],
                            required=True, default='performance')
    number = fields.Char('BG no.')
    bank = fields.Char()
    amount = fields.Monetary()
    currency_id = fields.Many2one(related='project_id.currency_id')
    issue_date = fields.Date()
    expiry_date = fields.Date(tracking=True)
    claim_date = fields.Date('Claim period ends')
    state = fields.Selection([('to_submit', 'To submit'), ('submitted', 'With client'), ('returned', 'Returned')],
                             default='to_submit', tracking=True)
    days_to_expiry = fields.Integer(compute='_compute_days', compute_sudo=True)

    def _compute_days(self):
        today = fields.Date.context_today(self)
        for g in self:
            g.days_to_expiry = (g.expiry_date - today).days if g.expiry_date else 0

    def action_submit(self):
        require(self.env, ['group_accounts_user'], 'Accounts submits bank guarantees.')
        self.write({'state': 'submitted'})

    def action_return(self):
        require(self.env, ['group_accounts_user'], 'Accounts records the return of a bank guarantee.')
        self.write({'state': 'returned'})
