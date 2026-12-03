from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import inr

PROJECT_TYPES = [
    ('hospital', 'Hospital'), ('hotel', 'Hotel'), ('educational', 'Educational'),
    ('industrial', 'Industrial'), ('residential', 'Residential / Commercial'),
    ('corporate', 'Corporate office / IT park'), ('infrastructure', 'Infrastructure'),
]


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    mw_service_id = fields.Many2one('mw.service', 'MEP service')
    mw_qty_per_ksqft = fields.Float('Quick BOQ qty per 1,000 sq ft',
                                    help='Used to build a first BOQ from the built-up area on an enquiry')
    mw_is_asset = fields.Boolean('Goes on the installed asset register',
                                 help='At handover each unit becomes an installed asset with warranty and service dates')
    mw_long_lead = fields.Boolean('Long-lead item', help='Must be on order before execution starts')
    mw_service_months = fields.Integer('Service interval (months)',
                                       help='Preventive service or statutory refill interval for installed assets')
    mw_warranty_months = fields.Integer('Warranty (months)', default=12)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    mw_project_type = fields.Selection(PROJECT_TYPES, 'Project type')
    mw_area_sqft = fields.Float('Built-up area (sq ft)')
    mw_service_ids = fields.Many2many('mw.service', string='MEP scope')
    mw_consultant_id = fields.Many2one('res.partner', 'MEP consultant / PMC')
    mw_site_city = fields.Char('Site city')
    mw_tender_due = fields.Date('Bid due on')
    mw_estimate = fields.Monetary('Quick estimate', compute='_compute_mw_estimate', store=True,
                                  currency_field='company_currency')
    mw_estimate_note = fields.Char('Estimate basis', compute='_compute_mw_estimate', store=True)
    mw_asset_id = fields.Many2one('mw.asset', 'From installed asset', help='Set when the lead was raised by service (spares, retrofit)')
    mw_amc_id = fields.Many2one('mw.amc', 'AMC renewal of')

    @api.depends('mw_area_sqft', 'mw_service_ids', 'mw_service_ids.rate_sqft')
    def _compute_mw_estimate(self):
        for lead in self:
            parts, total = [], 0.0
            for s in lead.mw_service_ids:
                v = (lead.mw_area_sqft or 0.0) * s.rate_sqft
                total += v
                parts.append('%s %s' % (s.code, inr(v)))
            lead.mw_estimate = total
            lead.mw_estimate_note = ' + '.join(parts) if parts else False

    def action_mw_estimate_to_revenue(self):
        for lead in self:
            lead.expected_revenue = lead.mw_estimate

    def action_mw_create_boq_quote(self):
        """Build a first BOQ quotation from the built-up area and the scope."""
        self.ensure_one()
        if not self.partner_id:
            raise UserError('Set the customer on the enquiry before building the BOQ.')
        if not self.mw_service_ids or not self.mw_area_sqft:
            raise UserError('Enter the built-up area and tick the MEP scope first.')
        products = self.env['product.product'].search([
            ('mw_service_id', 'in', self.mw_service_ids.ids), ('mw_qty_per_ksqft', '>', 0), ('sale_ok', '=', True)],
            order='mw_service_id, id')
        lines = []
        for p in products:
            qty = max(1.0, round(self.mw_area_sqft / 1000.0 * p.mw_qty_per_ksqft))
            lines.append((0, 0, {'product_id': p.id, 'product_uom_qty': qty}))
        order = self.env['sale.order'].create({
            'partner_id': self.partner_id.id,
            'opportunity_id': self.id,
            'user_id': self.user_id.id or self.env.uid,
            'team_id': self.team_id.id,
            'origin': self.name,
            'mw_is_mep': True,
            'mw_project_type': self.mw_project_type,
            'mw_service_ids': [(6, 0, self.mw_service_ids.ids)],
            'mw_consultant_id': self.mw_consultant_id.id,
            'mw_site_city': self.mw_site_city,
            'mw_area_sqft': self.mw_area_sqft,
            'order_line': lines,
        })
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'view_mode': 'form'}
