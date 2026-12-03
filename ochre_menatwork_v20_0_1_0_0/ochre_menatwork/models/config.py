from odoo import api, fields, models
from .common import P, DEFAULTS, param, require


class MwService(models.Model):
    _name = 'mw.service'
    _description = 'MEP Service Line'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    rate_sqft = fields.Float('Budget rate per sq ft (₹)', help='Used for the quick estimate on an enquiry')
    color = fields.Integer()
    active = fields.Boolean(default=True)

    _code_uniq = models.Constraint('UNIQUE(code)', 'Service code must be unique.')


class MwCheckTemplate(models.Model):
    _name = 'mw.check.template'
    _description = 'Checklist Template Line'
    _order = 'kind, sequence, id'

    name = fields.Char(required=True)
    kind = fields.Selection([('readiness', 'Site readiness'), ('testing', 'Testing and commissioning'),
                             ('handover', 'Handover')], required=True)
    service_id = fields.Many2one('mw.service', help='Empty means the line applies to every project')
    sequence = fields.Integer(default=10)
    test_type = fields.Selection([('none', 'Tick only'), ('earth', 'Earth resistance (ohm, max)'),
                                  ('ir', 'Insulation resistance (megaohm, min)'),
                                  ('hydro', 'Hydro test (bar, min held 2 h)'),
                                  ('flow', 'Flow / pressure (min)'), ('temp', 'Temperature (°C, max)')],
                                 default='none', required=True)
    limit = fields.Float(help='Earth: maximum ohm. IR: minimum megaohm. Hydro: test pressure in bar. Flow: minimum. Temp: maximum.')
    active = fields.Boolean(default=True)


class MwSettings(models.TransientModel):
    _name = 'mw.settings'
    _description = 'MEP Settings'

    margin_floor = fields.Float('Margin floor on quotations (%)')
    advance_pct = fields.Float('Mobilisation advance (%)')
    retention_pct = fields.Float('Retention on RA bills (%)')
    tds_pct = fields.Float('TDS deducted by client (%)')
    qty_tolerance_pct = fields.Float('BOQ quantity tolerance before variation (%)')
    exec_pct_for_testing = fields.Float('Work done before testing starts (% of contract)')
    po_head_limit = fields.Float('PO needs Purchase Head approval above (₹)')
    po_director_limit = fields.Float('PO needs Director approval above (₹)')
    expense_director_limit = fields.Float('Site expense needs Director approval above (₹)')
    drawing_sla_days = fields.Float('Drawing approval turnaround (days)')
    earth_max_ohm = fields.Float('Earth resistance limit (ohm)')
    ir_min_mohm = fields.Float('Insulation resistance minimum (megaohm)')
    hydro_factor = fields.Float('Hydro test factor (x working pressure)')
    sla_critical_h = fields.Float('SLA critical (hours)')
    sla_high_h = fields.Float('SLA high (hours)')
    sla_normal_h = fields.Float('SLA normal (hours)')
    amc_renewal_days = fields.Float('Open AMC renewal opportunity (days before end)')
    service_due_days = fields.Float('Open preventive ticket (days before due)')
    labour_share_pct = fields.Float('Installation labour share of budget (%)')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        for key in DEFAULTS:
            if key in fields_list:
                res[key] = param(self.env, key)
        return res

    def action_save(self):
        require(self.env, ['group_director'], 'Only a Director can change MEP settings.')
        icp = self.env['ir.config_parameter'].sudo()
        for key in DEFAULTS:
            icp.set_str(P + key, str(self[key]))
        if 'po_head_limit' in DEFAULTS:
            self.env.company.sudo().write({'po_double_validation': 'two_step',
                                           'po_double_validation_amount': self.po_head_limit})
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': 'Settings saved.', 'type': 'success', 'sticky': False}}
