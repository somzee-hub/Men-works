from markupsafe import Markup, escape
from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import param, require, is_director, inr

GST_RATE = 18.0


class MwRaBill(models.Model):
    _name = 'mw.ra.bill'
    _description = 'Running Account Bill'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'project_id, bill_no'

    name = fields.Char('Bill', compute='_compute_name', store=True)
    project_id = fields.Many2one('mw.project', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='project_id.partner_id', store=True, string='Client')
    company_id = fields.Many2one(related='project_id.company_id', store=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    bill_no = fields.Integer('RA no.', readonly=True)
    is_final = fields.Boolean('Final bill')
    date = fields.Date('Bill date', default=fields.Date.context_today)
    period_to = fields.Date('Work measured up to', default=fields.Date.context_today)
    line_ids = fields.One2many('mw.ra.bill.line', 'bill_id', 'Measurement')
    state = fields.Selection([('draft', 'Draft'), ('checked', 'Checked'), ('submitted', 'With client for certification'),
                              ('certified', 'Certified'), ('invoiced', 'Invoiced'), ('paid', 'Paid')],
                             default='draft', tracking=True)
    prepared_by = fields.Many2one('res.users', default=lambda s: s.env.user, readonly=True)
    checked_by = fields.Many2one('res.users', readonly=True)
    submitted_on = fields.Date(readonly=True, tracking=True)
    certified_on = fields.Date(readonly=True, tracking=True)
    certified_ref = fields.Char('Client certificate ref.')
    invoice_id = fields.Many2one('account.move', 'Tax invoice', readonly=True, copy=False)
    variation_approved_by = fields.Many2one('res.users', readonly=True, copy=False)
    needs_variation = fields.Boolean(compute='_compute_variation', compute_sudo=True)
    variation_note = fields.Text(compute='_compute_variation', compute_sudo=True)

    gross_amount = fields.Monetary('Work done this bill', compute='_compute_amounts', store=True)
    certified_amount = fields.Monetary('Certified by client', compute='_compute_amounts', store=True)
    client_cut = fields.Monetary('Cut by client', compute='_compute_amounts', store=True)
    retention_amount = fields.Monetary('Retention', compute='_compute_amounts', store=True)
    tds_amount = fields.Monetary('TDS', compute='_compute_amounts', store=True)
    advance_recovery = fields.Monetary('Advance recovery', compute='_compute_amounts', store=True)
    gst_amount = fields.Monetary('GST', compute='_compute_amounts', store=True)
    net_payable = fields.Monetary('Net payable by client', compute='_compute_amounts', store=True)
    payment_ids = fields.One2many('account.payment', 'mw_ra_bill_id', 'Receipts')
    received_amount = fields.Monetary('Received', compute='_compute_received', compute_sudo=True)
    balance_due = fields.Monetary('Balance due', compute='_compute_received', compute_sudo=True)
    days_pending = fields.Integer('Days waiting', compute='_compute_received', compute_sudo=True)

    @api.depends('project_id.name', 'bill_no', 'is_final')
    def _compute_name(self):
        for b in self:
            b.name = '%s RA-%02d%s' % (b.project_id.name or '', b.bill_no or 0, ' (Final)' if b.is_final else '')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('bill_no') and vals.get('project_id'):
                last = self.search([('project_id', '=', vals['project_id'])], order='bill_no desc', limit=1)
                vals['bill_no'] = (last.bill_no or 0) + 1
        return super().create(vals_list)

    @api.depends('line_ids.this_qty', 'line_ids.certified_qty', 'line_ids.rate', 'state',
                 'project_id.retention_pct', 'project_id.tds_pct', 'project_id.advance_pct')
    def _compute_amounts(self):
        for b in self:
            p = b.project_id
            b.gross_amount = sum(l.this_qty * l.rate for l in b.line_ids)
            cert = sum(l.certified_qty * l.rate for l in b.line_ids)
            base = cert if b.state in ('certified', 'invoiced', 'paid') else b.gross_amount
            b.certified_amount = cert if b.state in ('certified', 'invoiced', 'paid') else 0.0
            b.client_cut = b.gross_amount - cert if b.state in ('certified', 'invoiced', 'paid') else 0.0
            b.retention_amount = base * (p.retention_pct or 0.0) / 100.0
            b.tds_amount = base * (p.tds_pct or 0.0) / 100.0
            b.advance_recovery = base * (p.advance_pct or 0.0) / 100.0 if p.advance_pct else 0.0
            b.gst_amount = base * GST_RATE / 100.0
            b.net_payable = base + b.gst_amount - b.retention_amount - b.tds_amount - b.advance_recovery

    def _compute_received(self):
        today = fields.Date.context_today(self)
        for b in self:
            pays = b.payment_ids.filtered(lambda x: x.mw_receipt_type == 'ra_bill' and x.state in ('paid', 'reconciled'))
            b.received_amount = sum(pays.mapped('amount'))
            b.balance_due = b.net_payable - b.received_amount if b.state in ('invoiced', 'paid') else 0.0
            if b.state == 'submitted' and b.submitted_on:
                b.days_pending = (today - b.submitted_on).days
            elif b.state == 'invoiced' and b.invoice_id.invoice_date:
                b.days_pending = (today - b.invoice_id.invoice_date).days
            else:
                b.days_pending = 0

    def _compute_variation(self):
        tol = param(self.env, 'qty_tolerance_pct')
        for b in self:
            notes = []
            for l in b.line_ids.filtered(lambda x: x.this_qty and x.boq_line_id):
                cum = l.prev_qty + l.this_qty
                cap = l.boq_line_id.qty * (1 + tol / 100.0)
                if cum > cap + 1e-6:
                    notes.append('%s: %.0f billed against BOQ %.0f (+%.0f%%)' % (
                        l.boq_line_id.name, cum, l.boq_line_id.qty, (cum / l.boq_line_id.qty - 1) * 100 if l.boq_line_id.qty else 0))
            b.needs_variation = bool(notes) and not b.variation_approved_by
            b.variation_note = '\n'.join(notes) or False

    def action_fill_lines(self):
        for b in self:
            if b.state != 'draft':
                raise UserError('Lines can only be filled on a draft bill.')
            have = b.line_ids.mapped('boq_line_id')
            rows = []
            for l in b.project_id.boq_line_ids.filtered(lambda x: x not in have):
                rows.append({'bill_id': b.id, 'boq_line_id': l.id})
            if rows:
                self.env['mw.ra.bill.line'].create(rows)

    def action_check(self):
        require(self.env, ['group_accounts_head'], 'Only the Accounts Head or a Director checks an RA bill.')
        for b in self:
            if b.state != 'draft':
                raise UserError('%s is not a draft.' % b.name)
            if b.prepared_by == self.env.user and not self.env.su:
                raise UserError('You prepared %s. A different person must check it.' % b.name)
            if not b.gross_amount:
                raise UserError('Enter the quantities measured this period.')
            if b.needs_variation:
                raise UserError('Quantities exceed the BOQ beyond tolerance. Director approval of the variation is needed:\n%s'
                                % b.variation_note)
            b.line_ids.filtered(lambda l: not l.this_qty).unlink()
            b.write({'state': 'checked', 'checked_by': self.env.uid})

    def action_approve_variation(self):
        if not is_director(self.env):
            raise UserError('Only a Director approves a quantity variation.')
        for b in self:
            b.variation_approved_by = self.env.uid
            b.message_post(body=Markup('Variation approved by %s:<br/>%s') % (
                self.env.user.name, Markup('<br/>').join((b.variation_note or '').split('\n'))))

    def action_submit(self):
        require(self.env, ['group_accounts_user'], 'Billing submits RA bills to the client.')
        for b in self:
            if b.state != 'checked':
                raise UserError('%s must be checked before it goes to the client.' % b.name)
            b.write({'state': 'submitted', 'submitted_on': fields.Date.context_today(self)})

    def action_certify(self):
        require(self.env, ['group_accounts_user'], 'Billing records the client certification.')
        for b in self:
            if b.state != 'submitted':
                raise UserError('%s is not with the client.' % b.name)
            b.write({'state': 'certified', 'certified_on': fields.Date.context_today(self)})
            if b.client_cut > 1:
                b.message_post(body='Client certified %s against %s billed. Cut %s.' % (
                    inr(b.certified_amount), inr(b.gross_amount), inr(b.client_cut)))

    def _gst_taxes(self):
        company = self.company_id
        ct = self.env['account.chart.template'].with_company(company)
        intra = self.partner_id.state_id and self.partner_id.state_id == company.state_id
        tax = ct.ref('sgst_sale_18' if intra else 'igst_sale_18', raise_if_not_found=False)
        if tax:
            (tax | tax.children_tax_ids).sudo().write({'active': True})
        return tax

    def action_invoice(self):
        require(self.env, ['group_accounts_user'], 'Billing raises the tax invoice.')
        for b in self:
            if b.state != 'certified':
                raise UserError('Only a certified bill can be invoiced. %s is %s.' % (
                    b.name, dict(b._fields['state'].selection)[b.state]))
            tax = b._gst_taxes()
            by_service = {}
            for l in b.line_ids.filtered('certified_qty'):
                key = l.boq_line_id.service_id.name or 'MEP works'
                by_service[key] = by_service.get(key, 0.0) + l.certified_qty * l.rate
            inv = self.env['account.move'].create({
                'move_type': 'out_invoice', 'partner_id': b.partner_id.id,
                'invoice_date': self.env.context.get('mw_invoice_date') or fields.Date.context_today(self), 'mw_ra_bill_id': b.id,
                'ref': b.name, 'invoice_origin': b.project_id.sale_order_id.name or b.project_id.name,
                'invoice_line_ids': [(0, 0, {
                    'name': '%s works, %s (certified %s)' % (k, b.name, b.certified_ref or ''),
                    'quantity': 1, 'price_unit': v, 'tax_ids': [(6, 0, tax.ids)] if tax else False,
                }) for k, v in by_service.items()],
            })
            inv.action_post()
            b.write({'state': 'invoiced', 'invoice_id': inv.id})

    def action_receipt(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mw.receipt.wizard', 'view_mode': 'form', 'target': 'new',
                'context': {'default_project_id': self.project_id.id, 'default_receipt_type': 'ra_bill',
                            'default_ra_bill_id': self.id, 'default_amount': self.balance_due}}

    def action_view_invoice(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.invoice_id.id, 'view_mode': 'form'}

    def _refresh_paid(self):
        self.env.flush_all()
        self.env.invalidate_all()
        for b in self.filtered(lambda x: x.state == 'invoiced'):
            if b.balance_due <= 1.0:
                b.state = 'paid'
                b.activity_ids.action_feedback('Paid')


class MwRaBillLine(models.Model):
    _name = 'mw.ra.bill.line'
    _description = 'RA Bill Measurement Line'
    _order = 'bill_id, sequence, id'

    bill_id = fields.Many2one('mw.ra.bill', required=True, ondelete='cascade', index=True)
    boq_line_id = fields.Many2one('mw.boq.line', 'BOQ item', required=True, ondelete='cascade')
    sequence = fields.Integer(related='boq_line_id.sequence', store=True)
    service_id = fields.Many2one(related='boq_line_id.service_id', store=True)
    uom_id = fields.Many2one(related='boq_line_id.uom_id')
    boq_qty = fields.Float(related='boq_line_id.qty', string='BOQ qty')
    rate = fields.Float(related='boq_line_id.rate', store=True)
    prev_qty = fields.Float('Up to previous bill', compute='_compute_prev', store=True, digits='Product Unit')
    this_qty = fields.Float('This bill', digits='Product Unit')
    certified_qty = fields.Float('Certified', digits='Product Unit')
    amount = fields.Float('Amount', compute='_compute_amount')

    @api.depends('boq_line_id', 'bill_id.bill_no')
    def _compute_prev(self):
        for l in self:
            earlier = self.search([('boq_line_id', '=', l.boq_line_id.id), ('bill_id.bill_no', '<', l.bill_id.bill_no),
                                   ('bill_id.project_id', '=', l.bill_id.project_id.id)]) if l.boq_line_id else []
            l.prev_qty = sum(e.this_qty for e in earlier)

    def _compute_amount(self):
        for l in self:
            l.amount = l.this_qty * l.rate

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'this_qty' in vals and 'certified_qty' not in vals:
                vals['certified_qty'] = vals['this_qty']
        return super().create(vals_list)

    def write(self, vals):
        if 'this_qty' in vals and 'certified_qty' not in vals:
            draft = self.filtered(lambda l: l.bill_id.state in ('draft', 'checked'))
            if draft:
                super(MwRaBillLine, draft).write(dict(vals, certified_qty=vals['this_qty']))
                return super(MwRaBillLine, self - draft).write(vals) if self - draft else True
        return super().write(vals)


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    mw_project_id = fields.Many2one('mw.project', 'MEP project', index=True)
    mw_ra_bill_id = fields.Many2one('mw.ra.bill', 'RA bill', index=True)
    mw_receipt_type = fields.Selection([('advance', 'Mobilisation advance'), ('ra_bill', 'Against RA bill'),
                                        ('retention', 'Retention release'), ('other', 'Other')], 'MEP receipt type')


class AccountMove(models.Model):
    _inherit = 'account.move'

    mw_ra_bill_id = fields.Many2one('mw.ra.bill', 'RA bill', index=True, copy=False)
