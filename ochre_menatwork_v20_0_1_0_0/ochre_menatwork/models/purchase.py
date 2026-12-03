from odoo import fields, models
from odoo.exceptions import UserError
from .common import param, is_director, inr


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    mw_project_id = fields.Many2one('mw.project', 'MEP project', index=True, tracking=True)
    mw_approval_note = fields.Char('Approval rule', compute='_compute_mw_approval_note')

    def _mw_needs_director(self):
        return self.amount_total > param(self.env, 'po_director_limit')

    def _mw_needs_approval(self):
        c = self.company_id
        return c.po_double_validation == 'two_step' and self.amount_total >= self.env.company.currency_id._convert(
            c.po_double_validation_amount, self.currency_id, c, self.date_order or fields.Date.today())

    def _compute_mw_approval_note(self):
        for po in self:
            if po._mw_needs_director():
                po.mw_approval_note = 'Above %s: Director approves' % inr(param(self.env, 'po_director_limit'))
            elif po._mw_needs_approval():
                po.mw_approval_note = 'Above %s: Purchase Head approves' % inr(po.company_id.po_double_validation_amount)
            else:
                po.mw_approval_note = 'Within executive limit'

    def _approval_allowed(self):
        self.ensure_one()
        if self.env.su:
            return True
        director = is_director(self.env)
        if self._mw_needs_director() and not director:
            return False
        if (self._mw_needs_approval() or self._mw_needs_director()) and self.create_uid == self.env.user and not director:
            return False
        return super()._approval_allowed()

    def button_approve(self, force=False):
        self._check_approval_allowed()
        return super().button_approve(force=force)

    def _check_approval_allowed(self):
        if self.env.su:
            return
        for po in self:
            if not po._approval_allowed():
                if po._mw_needs_director() and not is_director(self.env):
                    raise UserError('%s is %s, above the %s limit. Only a Director can approve it.' % (
                        po.name, inr(po.amount_total), inr(param(self.env, 'po_director_limit'))))
                if po.create_uid == self.env.user:
                    raise UserError('You raised %s. A different person must approve it.' % po.name)
                raise UserError('Only the Purchase Head or a Director can approve %s.' % po.name)
