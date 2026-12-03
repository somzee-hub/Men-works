import logging

from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import is_director

_logger = logging.getLogger(__name__)


class MwDemoRecord(models.Model):
    _name = 'mw.demo.record'
    _description = 'Record created by the demo scenario'

    res_model = fields.Char(required=True, index=True)
    res_id = fields.Integer(required=True)


class MwDemo(models.AbstractModel):
    _name = 'mw.demo'
    _description = 'Demo data entry points'

    @api.model
    def load_demo(self):
        from .. import demo_loader, hooks
        users = hooks._setup_users(self.env)
        return demo_loader.load(self.env, users)

    @api.model
    def remove_demo(self):
        from .. import demo_loader
        return demo_loader.unload(self.env)


class MwDemoWizard(models.TransientModel):
    _name = 'mw.demo.wizard'
    _description = 'Demo Data'

    demo_loaded = fields.Boolean(compute='_compute_status')
    record_count = fields.Integer(compute='_compute_status')
    waiting = fields.Html('Waiting for the presenter', compute='_compute_status')

    def _compute_status(self):
        from .. import demo_loader
        for w in self:
            w.demo_loaded = demo_loader.is_loaded(self.env)
            w.record_count = self.env['mw.demo.record'].sudo().search_count([])
            w.waiting = demo_loader.waiting_html(self.env) if w.demo_loaded else False

    def _check(self):
        if not is_director(self.env):
            raise UserError('Only a Director or the Ochre admin can load or remove demo data.')

    def action_load(self):
        self._check()
        from .. import demo_loader
        if demo_loader.is_loaded(self.env):
            raise UserError('Demo data is already loaded. Use Reload to start fresh from today.')
        if self.env['mw.project'].sudo().search_count([]):
            raise UserError('This database already has MEP projects. Demo data loads only on an empty database.')
        self.env['mw.demo'].sudo().load_demo()
        return self._reopen()

    def action_reload(self):
        self._check()
        from .. import demo_loader
        demo_loader.unload(self.env)
        self.env['mw.demo'].sudo().load_demo()
        return self._reopen()

    def action_unload(self):
        self._check()
        from .. import demo_loader
        demo_loader.unload(self.env)
        return self._reopen()

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'res_model': 'mw.demo.wizard', 'view_mode': 'form',
                'target': 'current', 'name': 'Demo Data'}
