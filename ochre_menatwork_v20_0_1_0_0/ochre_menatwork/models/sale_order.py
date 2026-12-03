from markupsafe import Markup, escape
from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import param, require, is_director
from .crm_lead import PROJECT_TYPES


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    mw_is_mep = fields.Boolean('MEP contract')
    mw_project_type = fields.Selection(PROJECT_TYPES, 'Project type')
    mw_service_ids = fields.Many2many('mw.service', string='MEP scope')
    mw_consultant_id = fields.Many2one('res.partner', 'MEP consultant / PMC')
    mw_site_city = fields.Char('Site city')
    mw_area_sqft = fields.Float('Built-up area (sq ft)')
    mw_cost_total = fields.Monetary('Estimated cost', compute='_compute_mw_margin', store=True)
    mw_margin_amount = fields.Monetary('Estimated margin', compute='_compute_mw_margin', store=True)
    mw_margin_pct = fields.Float('Margin %', compute='_compute_mw_margin', store=True, aggregator='avg')
    mw_below_floor = fields.Boolean('Below margin floor', compute='_compute_mw_margin', store=True)
    mw_margin_state = fields.Selection([('ok', 'Within policy'), ('to_approve', 'Waiting for Director'),
                                        ('approved', 'Approved by Director'), ('refused', 'Refused')],
                                       default='ok', copy=False, tracking=True, string='Margin approval')
    mw_margin_approved_by = fields.Many2one('res.users', 'Margin approved by', copy=False, readonly=True)
    mw_margin_reason = fields.Char('Reason for lower margin', copy=False)
    mw_revision = fields.Integer('Revision', default=0, copy=False, tracking=True)
    mw_project_ids = fields.One2many('mw.project', 'sale_order_id', 'MEP projects')
    mw_project_count = fields.Integer(compute='_compute_mw_project_count')
    mw_validity_days = fields.Integer('Offer valid (days)', default=30)
    mw_payment_terms_text = fields.Text('Commercial terms', default=lambda s: (
        '10% mobilisation advance against advance bank guarantee.\n'
        'Running account bills monthly on measured work, payable in 30 days of certification.\n'
        '5% retention, released after the defect liability period against a performance guarantee.\n'
        'GST extra as applicable. Civil work, core cutting and statutory fees by client unless listed.'))

    @api.depends('order_line.price_subtotal', 'order_line.mw_cost_rate', 'order_line.product_uom_qty')
    def _compute_mw_margin(self):
        floor = param(self.env, 'margin_floor')
        for so in self:
            cost = sum(l.mw_cost_rate * l.product_uom_qty for l in so.order_line if not l.display_type)
            rev = so.amount_untaxed
            so.mw_cost_total = cost
            so.mw_margin_amount = rev - cost
            so.mw_margin_pct = (rev - cost) / rev * 100.0 if rev else 0.0
            so.mw_below_floor = bool(so.mw_is_mep and rev and so.mw_margin_pct < floor)

    def _compute_mw_project_count(self):
        for so in self:
            so.mw_project_count = len(so.mw_project_ids)

    def action_mw_request_margin_approval(self):
        for so in self:
            if not so.mw_below_floor:
                raise UserError('This quotation is within the margin floor. No approval is needed.')
            if not so.mw_margin_reason:
                raise UserError('Write the reason for the lower margin before asking the Director.')
            so.mw_margin_state = 'to_approve'
            directors = self.env.ref('ochre_menatwork.group_director').all_user_ids.filtered(lambda u: u.login != 'ochre')
            for d in directors[:2]:
                so.activity_schedule('mail.mail_activity_data_todo', user_id=d.id,
                                     summary='Approve margin %.1f%% on %s' % (so.mw_margin_pct, so.name))
            so.message_post(body='Margin approval requested at %.1f%% (floor %.1f%%). Reason: %s'
                                 % (so.mw_margin_pct, param(self.env, 'margin_floor'), so.mw_margin_reason))

    def action_mw_approve_margin(self):
        if not is_director(self.env):
            raise UserError('Only a Director can approve a quotation below the margin floor.')
        for so in self:
            so.write({'mw_margin_state': 'approved', 'mw_margin_approved_by': self.env.uid})
            so.activity_ids.filtered(lambda a: 'Approve margin' in (a.summary or '')).action_feedback('Approved')
            so.message_post(body='Margin %.1f%% approved by %s.' % (so.mw_margin_pct, self.env.user.name))

    def action_mw_refuse_margin(self):
        if not is_director(self.env):
            raise UserError('Only a Director can refuse a margin request.')
        for so in self:
            so.mw_margin_state = 'refused'
            so.activity_ids.filtered(lambda a: 'Approve margin' in (a.summary or '')).action_feedback('Refused')
            so.message_post(body='Margin request refused by %s. Revise the price.' % self.env.user.name)

    def action_mw_new_revision(self):
        for so in self:
            if so.state not in ('draft', 'sent'):
                raise UserError('Only a quotation can be revised.')
            so.mw_revision += 1
            if so.mw_margin_state in ('approved', 'refused', 'to_approve'):
                so.mw_margin_state = 'ok'
            so.message_post(body='Revision R%s opened.' % so.mw_revision)

    def action_confirm(self):
        for so in self.filtered('mw_is_mep'):
            if so.mw_below_floor and so.mw_margin_state != 'approved':
                raise UserError('%s is at %.1f%% margin, below the %.1f%% floor. Ask the Director to approve it first.'
                                % (so.name, so.mw_margin_pct, param(self.env, 'margin_floor')))
        res = super().action_confirm()
        for so in self.filtered(lambda s: s.mw_is_mep and not s.mw_project_ids):
            self.env['mw.project'].sudo()._create_from_order(so)
        return res

    def action_mw_open_projects(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('ochre_menatwork.action_mw_project')
        action['domain'] = [('sale_order_id', '=', self.id)]
        if len(self.mw_project_ids) == 1:
            action.update(view_mode='form', res_id=self.mw_project_ids.id, views=[(False, 'form')])
        return action


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    mw_service_id = fields.Many2one(related='product_id.mw_service_id', string='Service line', store=True)
    mw_cost_rate = fields.Float('Cost rate', compute='_compute_mw_cost_rate', store=True, readonly=False,
                                digits='Product Price')

    def _action_launch_stock_rule(self, *, previous_product_uom_qty=False):
        # MEP contract lines are installed at site through project purchase, not shipped from stock
        lines = self.filtered(lambda l: not l.order_id.mw_is_mep)
        return super(SaleOrderLine, lines)._action_launch_stock_rule(previous_product_uom_qty=previous_product_uom_qty)

    @api.depends('product_id')
    def _compute_mw_cost_rate(self):
        for line in self:
            line.mw_cost_rate = line.product_id.standard_price
