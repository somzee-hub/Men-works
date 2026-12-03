from markupsafe import Markup, escape
from odoo import api, fields, models
from odoo.exceptions import UserError
from ..models.common import require, is_director, inr
from ..models.project import NO_OVERRIDE, STAGE_LABEL


class MwGateOverride(models.TransientModel):
    _name = 'mw.gate.override'
    _description = 'Director Gate Override'

    project_id = fields.Many2one('mw.project', required=True)
    open_points = fields.Text(related='project_id.blocker')
    reason = fields.Text(required=True)

    def action_confirm(self):
        self.ensure_one()
        p = self.project_id
        if not is_director(self.env):
            raise UserError('Only a Director can override a gate.')
        if p.stage in NO_OVERRIDE:
            raise UserError('Statutory approvals cannot be overridden.')
        if not (self.reason or '').strip():
            raise UserError('Write the reason for the override.')
        p.sudo().override_count += 1
        p.message_post(body=Markup('Gate override out of %s. Open points at the time:<br/>%s') % (
            STAGE_LABEL[p.stage], Markup('<br/>').join((p.blocker or '').split('\n'))))
        p._advance(override_reason=self.reason)
        return {'type': 'ir.actions.act_window_close'}


class MwReceiptWizard(models.TransientModel):
    _name = 'mw.receipt.wizard'
    _description = 'Record Receipt from Client'

    project_id = fields.Many2one('mw.project', required=True)
    receipt_type = fields.Selection([('advance', 'Mobilisation advance'), ('ra_bill', 'Against RA bill'),
                                     ('retention', 'Retention release')], required=True, default='ra_bill')
    ra_bill_id = fields.Many2one('mw.ra.bill', 'RA bill', domain="[('project_id', '=', project_id), ('state', '=', 'invoiced')]")
    amount = fields.Monetary(required=True)
    currency_id = fields.Many2one(related='project_id.currency_id')
    date = fields.Date(default=fields.Date.context_today, required=True)
    reference = fields.Char('UTR / cheque no.')
    journal_id = fields.Many2one('account.journal', domain=[('type', '=', 'bank')],
                                 default=lambda s: s.env['account.journal'].search([('type', '=', 'bank')], limit=1))
    hint = fields.Char(compute='_compute_hint')

    @api.depends('receipt_type', 'project_id', 'ra_bill_id')
    def _compute_hint(self):
        for w in self:
            p = w.project_id
            if w.receipt_type == 'advance':
                w.hint = 'Advance due %s, received %s' % (inr(p.advance_amount), inr(p.advance_received))
            elif w.receipt_type == 'retention':
                w.hint = 'Retention held %s' % inr(p.retention_held)
            elif w.ra_bill_id:
                w.hint = 'Net payable %s, received %s' % (inr(w.ra_bill_id.net_payable), inr(w.ra_bill_id.received_amount))
            else:
                w.hint = False

    @api.onchange('receipt_type', 'ra_bill_id')
    def _onchange_type(self):
        p = self.project_id
        if self.receipt_type == 'advance':
            self.amount = max(0.0, p.advance_amount - p.advance_received)
        elif self.receipt_type == 'retention':
            self.amount = p.retention_held
        elif self.ra_bill_id:
            self.amount = self.ra_bill_id.balance_due

    def action_confirm(self):
        self.ensure_one()
        require(self.env, ['group_accounts_user'], 'Only Accounts records receipts from clients.')
        if self.amount <= 0:
            raise UserError('Enter the amount received.')
        p = self.project_id
        tags = {'mw_project_id': p.id, 'mw_receipt_type': self.receipt_type}
        if self.receipt_type == 'ra_bill':
            bill = self.ra_bill_id
            if not bill or bill.state != 'invoiced' or not bill.invoice_id:
                raise UserError('Choose an invoiced RA bill.')
            pay = self._mw_register(bill.invoice_id, self.amount)
            pay.write(dict(tags, mw_ra_bill_id=bill.id))
            bill._refresh_paid()
        elif self.receipt_type == 'advance':
            pay = self.env['account.payment'].create(dict(tags, **{
                'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': p.partner_id.id,
                'amount': self.amount, 'date': self.date, 'journal_id': self.journal_id.id,
                'memo': 'Mobilisation advance %s %s' % (p.name, self.reference or ''),
            }))
            pay.action_post()
            p.activity_ids.filtered(lambda a: 'advance' in (a.summary or '').lower()).action_feedback('Advance received')
        else:
            invoices = p.ra_bill_ids.mapped('invoice_id').filtered(lambda m: m.amount_residual > 0).sorted('invoice_date')
            left = self.amount
            pay = self.env['account.payment']
            for inv in invoices:
                if left <= 0:
                    break
                part = min(left, inv.amount_residual)
                pay |= self._mw_register(inv, part)
                left -= part
            if left > 1:
                pay |= self.env['account.payment'].create({
                    'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': p.partner_id.id,
                    'amount': left, 'date': self.date, 'journal_id': self.journal_id.id,
                    'memo': 'Retention release %s' % p.name})
                pay.filtered(lambda x: x.state == 'draft').action_post()
            pay.write(tags)
        return {'type': 'ir.actions.act_window_close'}

    def _mw_register(self, invoice, amount):
        reg = self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice.ids).create({
                'amount': amount, 'payment_date': self.date, 'journal_id': self.journal_id.id,
                'communication': '%s %s' % (invoice.name, self.reference or ''),
                'payment_difference_handling': 'open',
            })
        return reg._create_payments()
