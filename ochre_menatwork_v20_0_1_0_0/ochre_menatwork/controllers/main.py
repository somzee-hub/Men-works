from odoo import http
from odoo.http import request

from ..models.project import STAGES
from ..models.common import inr


class MwTrack(http.Controller):

    @http.route('/mw/track/<string:token>', type='http', auth='public', website=False, sitemap=False)
    def track(self, token, **kw):
        if not token or len(token) < 20:
            return request.not_found()
        project = request.env['mw.project'].sudo().search([('access_token', '=', token)], limit=1)
        if not project:
            return request.not_found()
        keys = [s[0] for s in STAGES]
        idx = keys.index(project.stage)
        steps = [{'label': label, 'state': 'done' if i < idx else ('now' if i == idx else 'next')}
                 for i, (k, label) in enumerate(STAGES)]
        values = {
            'p': project, 'steps': steps, 'inr': inr,
            'drawings': project.submittal_ids.filtered(lambda s: s.state in ('submitted', 'comments')),
            'hindrances': project.hindrance_ids.filtered(lambda h: h.state == 'open' and h.responsible in ('client', 'civil', 'consultant')),
            'bills': project.ra_bill_ids.filtered(lambda b: b.state in ('submitted', 'certified', 'invoiced')),
        }
        return request.render('ochre_menatwork.track_page', values)
