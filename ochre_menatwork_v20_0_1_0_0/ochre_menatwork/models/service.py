from datetime import timedelta
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import param, require


class MwAsset(models.Model):
    _name = 'mw.asset'
    _description = 'Installed Asset'
    _inherit = ['mail.thread']
    _order = 'next_service_due, id'

    name = fields.Char(required=True)
    tag = fields.Char('Asset tag')
    project_id = fields.Many2one('mw.project', 'Project', index=True)
    partner_id = fields.Many2one('res.partner', 'Client', required=True, index=True)
    product_id = fields.Many2one('product.product', 'Equipment')
    service_id = fields.Many2one('mw.service', 'Service')
    location = fields.Char('Location in building')
    serial_no = fields.Char('Make serial no.')
    installed_on = fields.Date()
    warranty_end = fields.Date(tracking=True)
    service_interval = fields.Integer('Service every (months)')
    next_service_due = fields.Date('Next service / refill due', tracking=True)
    ticket_ids = fields.One2many('mw.ticket', 'asset_id')
    active = fields.Boolean(default=True)
    under_warranty = fields.Boolean(compute='_compute_cover', compute_sudo=True)
    amc_id = fields.Many2one('mw.amc', 'Running AMC', compute='_compute_cover', compute_sudo=True)
    coverage = fields.Selection([('warranty', 'Warranty'), ('amc', 'AMC'), ('chargeable', 'Chargeable')],
                                compute='_compute_cover', compute_sudo=True)
    due_in_days = fields.Integer(compute='_compute_cover', compute_sudo=True)

    def _compute_cover(self):
        today = fields.Date.context_today(self)
        amcs = self.env['mw.amc'].search([('state', '=', 'running'), ('partner_id', 'in', self.mapped('partner_id').ids)])
        for a in self:
            a.under_warranty = bool(a.warranty_end and a.warranty_end >= today)
            amc = amcs.filtered(lambda m: m.partner_id == a.partner_id and (not m.service_ids or a.service_id in m.service_ids))[:1]
            a.amc_id = amc.id or False
            a.coverage = 'warranty' if a.under_warranty else ('amc' if amc else 'chargeable')
            a.due_in_days = (a.next_service_due - today).days if a.next_service_due else 0


class MwTicket(models.Model):
    _name = 'mw.ticket'
    _description = 'Service Ticket'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'state, priority, opened_at'

    name = fields.Char(default='New', readonly=True, copy=False)
    subject = fields.Char(required=True)
    partner_id = fields.Many2one('res.partner', 'Client', required=True, index=True)
    asset_id = fields.Many2one('mw.asset', 'Asset')
    project_id = fields.Many2one('mw.project', 'Project')
    service_id = fields.Many2one('mw.service', 'Service')
    kind = fields.Selection([('breakdown', 'Breakdown'), ('complaint', 'Complaint'), ('preventive', 'Preventive service'),
                             ('refill', 'Statutory refill / test')], default='breakdown', required=True)
    priority = fields.Selection([('0', 'Critical'), ('1', 'High'), ('2', 'Normal')], default='2', required=True)
    opened_at = fields.Datetime(default=fields.Datetime.now, required=True)
    deadline = fields.Datetime('Resolve by', compute='_compute_deadline', store=True)
    user_id = fields.Many2one('res.users', 'Service engineer', tracking=True)
    technician_id = fields.Many2one('hr.employee.public', 'Technician')
    state = fields.Selection([('new', 'New'), ('assigned', 'Assigned'), ('in_progress', 'At site'),
                              ('resolved', 'Resolved'), ('closed', 'Closed')], default='new', tracking=True)
    resolved_at = fields.Datetime(readonly=True)
    description = fields.Text()
    root_cause = fields.Text()
    resolution = fields.Text()
    coverage = fields.Selection([('warranty', 'Warranty'), ('amc', 'AMC'), ('chargeable', 'Chargeable')])
    spares_order_id = fields.Many2one('sale.order', 'Spares quotation', readonly=True)
    sla_breached = fields.Boolean('SLA missed', compute='_compute_sla', compute_sudo=True, search='_search_sla')
    hours_open = fields.Float(compute='_compute_sla', compute_sudo=True)

    @api.depends('opened_at', 'priority')
    def _compute_deadline(self):
        hours = {'0': param(self.env, 'sla_critical_h'), '1': param(self.env, 'sla_high_h'), '2': param(self.env, 'sla_normal_h')}
        for t in self:
            t.deadline = t.opened_at + timedelta(hours=hours[t.priority or '2']) if t.opened_at else False

    def _compute_sla(self):
        now = fields.Datetime.now()
        for t in self:
            end = t.resolved_at or now
            t.hours_open = (end - t.opened_at).total_seconds() / 3600.0 if t.opened_at else 0.0
            t.sla_breached = bool(t.deadline and end > t.deadline)

    def _search_sla(self, operator, value):
        ids = self.search([]).filtered('sla_breached').ids
        return [('id', 'in' if bool(value) == (operator == '=') else 'not in', ids)]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mw.ticket') or 'New'
            if vals.get('asset_id'):
                a = self.env['mw.asset'].browse(vals['asset_id'])
                vals.setdefault('partner_id', a.partner_id.id)
                vals.setdefault('project_id', a.project_id.id)
                vals.setdefault('service_id', a.service_id.id)
                vals.setdefault('coverage', a.coverage)
        return super().create(vals_list)

    @api.onchange('asset_id')
    def _onchange_asset(self):
        if self.asset_id:
            self.partner_id = self.asset_id.partner_id
            self.project_id = self.asset_id.project_id
            self.service_id = self.asset_id.service_id
            self.coverage = self.asset_id.coverage

    def action_assign(self):
        require(self.env, ['group_service_head'], 'Only the Service Head assigns tickets.')
        for t in self:
            if not t.user_id:
                raise UserError('Choose the service engineer first.')
            t.state = 'assigned'

    def action_start(self):
        require(self.env, ['group_service_user'], 'Service engineers start tickets.')
        self.write({'state': 'in_progress'})

    def action_resolve(self):
        require(self.env, ['group_service_user'], 'Service engineers resolve tickets.')
        for t in self:
            if not t.resolution:
                raise UserError('Write what was done before resolving %s.' % t.name)
            t.write({'state': 'resolved', 'resolved_at': fields.Datetime.now()})
            if t.kind in ('preventive', 'refill') and t.asset_id and t.asset_id.service_interval:
                base = t.asset_id.next_service_due or fields.Date.context_today(self)
                t.asset_id.next_service_due = base + relativedelta(months=t.asset_id.service_interval)

    def action_close(self):
        require(self.env, ['group_service_head'], 'Only the Service Head closes tickets.')
        for t in self:
            if t.state != 'resolved':
                raise UserError('%s is not resolved yet.' % t.name)
            t.state = 'closed'

    def action_spares_quote(self):
        self.ensure_one()
        require(self.env, ['group_service_user'], 'Service raises spares quotations.')
        if self.coverage in ('warranty',):
            raise UserError('%s is under warranty. Spares are replaced free.' % self.asset_id.display_name)
        if not self.spares_order_id:
            self.spares_order_id = self.env['sale.order'].create({
                'partner_id': self.partner_id.id, 'origin': self.name,
                'note': 'Spares and service for %s: %s' % (self.asset_id.display_name or '', self.subject),
            })
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.spares_order_id.id, 'view_mode': 'form'}

    @api.model
    def _cron_daily(self):
        today = fields.Date.context_today(self)
        due_days = int(param(self.env, 'service_due_days'))
        # preventive / refill tickets
        for a in self.env['mw.asset'].search([('next_service_due', '!=', False),
                                              ('next_service_due', '<=', today + timedelta(days=due_days))]):
            open_t = self.search_count([('asset_id', '=', a.id), ('kind', 'in', ('preventive', 'refill')),
                                        ('state', 'not in', ('resolved', 'closed'))])
            if not open_t:
                refill = a.service_id.code == 'FIRE'
                self.create({'subject': '%s due %s: %s' % ('Refill / test' if refill else 'Preventive service',
                                                           a.next_service_due.strftime('%d %b %Y'), a.name),
                             'asset_id': a.id, 'kind': 'refill' if refill else 'preventive', 'priority': '2'})
        # AMC status and renewal opportunities
        Amc = self.env['mw.amc']
        Amc.search([('state', '=', 'running'), ('date_end', '<', today)]).write({'state': 'expired'})
        ren_days = int(param(self.env, 'amc_renewal_days'))
        for amc in Amc.search([('state', '=', 'running'), ('date_end', '<=', today + timedelta(days=ren_days)),
                               ('renewal_lead_id', '=', False)]):
            amc._create_renewal_lead()
        return True


class MwAmc(models.Model):
    _name = 'mw.amc'
    _description = 'Annual Maintenance Contract'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_end'

    name = fields.Char(default='New', readonly=True, copy=False)
    partner_id = fields.Many2one('res.partner', 'Client', required=True)
    project_id = fields.Many2one('mw.project', 'Project')
    service_ids = fields.Many2many('mw.service', string='Services covered')
    kind = fields.Selection([('comprehensive', 'Comprehensive (with spares)'), ('labour', 'Non-comprehensive (labour only)')],
                            default='labour', required=True)
    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True, tracking=True)
    value = fields.Monetary('Contract value (per year)')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    visits_per_year = fields.Integer(default=4)
    visit_ids = fields.One2many('mw.amc.visit', 'amc_id')
    state = fields.Selection([('draft', 'Draft'), ('running', 'Running'), ('expired', 'Expired'), ('renewed', 'Renewed')],
                             default='draft', tracking=True)
    renewal_lead_id = fields.Many2one('crm.lead', 'Renewal opportunity', readonly=True)
    days_left = fields.Integer(compute='_compute_days', compute_sudo=True)
    visits_done = fields.Integer(compute='_compute_days', compute_sudo=True)
    visits_missed = fields.Integer(compute='_compute_days', compute_sudo=True)

    def _compute_days(self):
        today = fields.Date.context_today(self)
        for m in self:
            m.days_left = (m.date_end - today).days if m.date_end else 0
            m.visits_done = len(m.visit_ids.filtered(lambda v: v.state == 'done'))
            m.visits_missed = len(m.visit_ids.filtered(lambda v: v.state == 'planned' and v.date < today))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mw.amc') or 'New'
        return super().create(vals_list)

    def action_start(self):
        require(self.env, ['group_service_head'], 'Only the Service Head starts an AMC.')
        for m in self:
            if not m.visit_ids and m.visits_per_year:
                step = 12 // max(1, m.visits_per_year)
                rows = [{'amc_id': m.id, 'date': m.date_start + relativedelta(months=step * i, days=14)}
                        for i in range(m.visits_per_year)]
                self.env['mw.amc.visit'].create(rows)
            m.state = 'running'

    def _create_renewal_lead(self):
        for m in self:
            lead = self.env['crm.lead'].create({
                'name': 'AMC renewal: %s (%s)' % (m.partner_id.name, ', '.join(m.service_ids.mapped('name'))),
                'type': 'opportunity', 'partner_id': m.partner_id.id, 'mw_amc_id': m.id,
                'expected_revenue': round(m.value * 1.08, -2),
                'date_deadline': m.date_end,
                'user_id': self.env.ref('ochre_menatwork.group_service_head').all_user_ids.filtered(
                    lambda u: u.login not in ('ochre', '__system__') and not u.has_group('ochre_menatwork.group_director'))[:1].id or False,
                'description': 'Renewal of %s ending %s. Current value %s.' % (m.name, m.date_end, m.value),
            })
            m.renewal_lead_id = lead.id
            m.message_post(body='Renewal opportunity opened in CRM.')

    def action_create_renewal(self):
        require(self.env, ['group_service_user'], 'Service raises AMC renewals.')
        self.filtered(lambda m: not m.renewal_lead_id)._create_renewal_lead()


class MwAmcVisit(models.Model):
    _name = 'mw.amc.visit'
    _description = 'AMC Visit'
    _order = 'date'

    amc_id = fields.Many2one('mw.amc', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='amc_id.partner_id', store=True)
    date = fields.Date(required=True)
    technician_id = fields.Many2one('hr.employee.public', 'Technician')
    state = fields.Selection([('planned', 'Planned'), ('done', 'Done'), ('missed', 'Missed')], default='planned')
    notes = fields.Text('Visit report')

    def action_done(self):
        require(self.env, ['group_service_user'], 'Service records visits.')
        self.write({'state': 'done'})
