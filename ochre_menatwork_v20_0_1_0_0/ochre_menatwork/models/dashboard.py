from datetime import timedelta

from odoo import api, fields, models
from .common import inr
from .project import STAGES


class MwDashboard(models.AbstractModel):
    _name = 'mw.dashboard'
    _description = 'MEP Control Room'

    @api.model
    def _ochre_logo_uri(self):
        import base64
        from odoo.tools import file_open
        with file_open('ochre_menatwork/static/src/img/ochre-logo.png', 'rb') as f:
            return 'data:image/png;base64,' + base64.b64encode(f.read()).decode()

    def _can(self, model):
        try:
            return self.env[model].has_access('read')
        except Exception:
            return False

    def _tile(self, label, value, model, domain, tone='neutral', sub=None, money=False):
        return {'label': label, 'value': value, 'model': model, 'domain': domain, 'tone': tone,
                'sub': sub or '', 'money': money}

    @api.model
    def get_data(self):
        env = self.env
        user = env.user
        today = fields.Date.context_today(self)
        show_money = user.has_group('ochre_menatwork.group_director') or user.has_group('ochre_menatwork.group_accounts_user') \
            or user.has_group('ochre_menatwork.group_projects_head')
        rows = []

        # ---------------- Sales
        if self._can('crm.lead') and self._can('sale.order'):
            leads = env['crm.lead'].search([('type', '=', 'opportunity'), ('probability', '<', 100), ('active', '=', True)])
            due = leads.filtered(lambda l: l.mw_tender_due and today <= l.mw_tender_due <= today + timedelta(days=7))
            appr = env['sale.order'].search([('mw_margin_state', '=', 'to_approve'), ('state', 'in', ('draft', 'sent'))])
            quotes = env['sale.order'].search([('mw_is_mep', '=', True), ('state', 'in', ('draft', 'sent'))])
            tiles = [
                self._tile('Open enquiries', len(leads), 'crm.lead', [('id', 'in', leads.ids)],
                           sub=inr(sum(leads.mapped('expected_revenue'))) + ' pipeline' if show_money else ''),
                self._tile('Bids due in 7 days', len(due), 'crm.lead', [('id', 'in', due.ids)], 'amber' if due else 'green'),
                self._tile('Quotations out', len(quotes), 'sale.order', [('id', 'in', quotes.ids)],
                           sub=inr(sum(quotes.mapped('amount_untaxed'))) if show_money else ''),
                self._tile('Below margin, waiting Director', len(appr), 'sale.order', [('id', 'in', appr.ids)],
                           'red' if appr else 'green'),
            ]
            rows.append({'title': 'Sales and estimation', 'tiles': tiles})

        # ---------------- Execution
        projects = env['mw.project'].search([]) if self._can('mw.project') else env['mw.project']
        live = projects.filtered(lambda p: p.stage not in ('dlp', 'closed'))
        if self._can('mw.project'):
            blocked = live.filtered('is_blocked')
            late = live.filtered(lambda p: p.delay_days > 0)
            tiles = [
                self._tile('Live projects', len(live), 'mw.project', [('id', 'in', live.ids)],
                           sub=inr(sum(live.mapped('contract_value'))) + ' order book' if show_money else ''),
                self._tile('Stuck at a gate', len(blocked), 'mw.project', [('id', 'in', blocked.ids)],
                           'red' if blocked else 'green'),
                self._tile('Past planned completion', len(late), 'mw.project', [('id', 'in', late.ids)],
                           'red' if late else 'green',
                           sub=('worst %s days' % max(late.mapped('delay_days'))) if late else ''),
            ]
            if self._can('mw.submittal'):
                dl = env['mw.submittal'].search([('state', '=', 'submitted')]).filtered('is_late')
                tiles.append(self._tile('Drawings late with consultant', len(dl), 'mw.submittal', [('id', 'in', dl.ids)],
                                        'amber' if dl else 'green'))
            if self._can('mw.material.line'):
                ml = env['mw.material.line'].search([]).filtered('is_late')
                tiles.append(self._tile('Materials late for site', len(ml), 'mw.material.line', [('id', 'in', ml.ids)],
                                        'red' if ml.filtered('long_lead') else ('amber' if ml else 'green'),
                                        sub='%d long-lead' % len(ml.filtered('long_lead'))))
            if self._can('mw.hindrance'):
                hi = env['mw.hindrance'].search([('state', '=', 'open')])
                tiles.append(self._tile('Open hindrances', len(hi), 'mw.hindrance', [('id', 'in', hi.ids)],
                                        'red' if hi.filtered(lambda h: h.severity == 'critical') else ('amber' if hi else 'green'),
                                        sub='%d critical' % len(hi.filtered(lambda h: h.severity == 'critical'))))
            rows.append({'title': 'Execution', 'tiles': tiles})

        # ---------------- Cash
        if show_money and self._can('mw.ra.bill'):
            bills = env['mw.ra.bill'].search([])
            sub = bills.filtered(lambda b: b.state == 'submitted')
            cni = bills.filtered(lambda b: b.state == 'certified')
            unpaid = bills.filtered(lambda b: b.state == 'invoiced')
            overdue = unpaid.filtered(lambda b: b.days_pending > 30)
            adv = projects.filtered(lambda p: p.stage in ('wo', 'mobilise') and p.advance_amount - p.advance_received > 1)
            ret = projects.filtered(lambda p: p.retention_held > 1)
            g = env['mw.guarantee'].search([('state', '=', 'submitted'), ('expiry_date', '<=', today + timedelta(days=30))])
            draft = bills.filtered(lambda b: b.state in ('draft', 'checked'))
            tiles = [
                self._tile('Advance not received', inr(sum((p.advance_amount - p.advance_received) for p in adv)), 'mw.project',
                           [('id', 'in', adv.ids)], 'red' if adv else 'green', '%d projects' % len(adv), True),
                self._tile('Bills not yet sent', inr(sum(draft.mapped('gross_amount'))), 'mw.ra.bill', [('id', 'in', draft.ids)],
                           'amber' if draft else 'green', '%d bill%s' % (len(draft), '' if len(draft) == 1 else 's'), True),
                self._tile('With client for certification', inr(sum(sub.mapped('gross_amount'))), 'mw.ra.bill', [('id', 'in', sub.ids)],
                           'red' if sub.filtered(lambda b: b.days_pending > 15) else ('amber' if sub else 'green'),
                           '%d bill%s, oldest %s days' % (len(sub), '' if len(sub) == 1 else 's', max(sub.mapped('days_pending') or [0])), True),
                self._tile('Certified, not invoiced', inr(sum(cni.mapped('certified_amount'))), 'mw.ra.bill', [('id', 'in', cni.ids)],
                           'amber' if cni else 'green', '%d bill%s' % (len(cni), '' if len(cni) == 1 else 's'), True),
                self._tile('Invoiced, not received', inr(sum(unpaid.mapped('balance_due'))), 'mw.ra.bill', [('id', 'in', unpaid.ids)],
                           'red' if overdue else ('amber' if unpaid else 'green'), '%d over 30 days' % len(overdue), True),
                self._tile('Retention held by clients', inr(sum(ret.mapped('retention_held'))), 'mw.project', [('id', 'in', ret.ids)],
                           'amber' if ret else 'green', '%d projects' % len(ret), True),
                self._tile('Bank guarantees expiring 30 days', len(g), 'mw.guarantee', [('id', 'in', g.ids)],
                           'red' if g else 'green', inr(sum(g.mapped('amount'))), True),
            ]
            rows.append({'title': 'Cash blocked', 'tiles': tiles})

        # ---------------- Service
        if self._can('mw.ticket'):
            open_t = env['mw.ticket'].search([('state', 'not in', ('resolved', 'closed'))])
            breached = open_t.filtered('sla_breached')
            tiles = [
                self._tile('Open service tickets', len(open_t), 'mw.ticket', [('id', 'in', open_t.ids)],
                           'amber' if open_t else 'green'),
                self._tile('Past SLA', len(breached), 'mw.ticket', [('id', 'in', breached.ids)], 'red' if breached else 'green'),
            ]
            if self._can('mw.asset'):
                due = env['mw.asset'].search([('next_service_due', '!=', False), ('next_service_due', '<=', today + timedelta(days=30))])
                wend = env['mw.asset'].search([('warranty_end', '>=', today), ('warranty_end', '<=', today + timedelta(days=60))])
                tiles.append(self._tile('Refill / service due 30 days', len(due), 'mw.asset', [('id', 'in', due.ids)],
                                        'amber' if due else 'green'))
                tiles.append(self._tile('Warranty ending 60 days', len(wend), 'mw.asset', [('id', 'in', wend.ids)],
                                        'amber' if wend else 'green', 'AMC opportunity'))
            if self._can('mw.amc'):
                ren = env['mw.amc'].search([('state', '=', 'running'), ('date_end', '<=', today + timedelta(days=60))])
                tiles.append(self._tile('AMC renewals due 60 days', len(ren), 'mw.amc', [('id', 'in', ren.ids)],
                                        'amber' if ren else 'green',
                                        inr(sum(ren.mapped('value'))) if show_money else ''))
            rows.append({'title': 'Service and AMC', 'tiles': tiles})

        # ---------------- Funnel and watch list
        funnel = []
        for key, label in STAGES:
            ps = projects.filtered(lambda p: p.stage == key)
            funnel.append({'key': key, 'label': label, 'count': len(ps),
                           'value': inr(sum(ps.mapped('contract_value'))) if show_money else '',
                           'blocked': len(ps.filtered('is_blocked')) if key != 'closed' else 0,
                           'domain': [('stage', '=', key)]})
        watch = []
        for p in live.sorted(lambda x: (-int(x.is_blocked), -x.delay_days)):
            watch.append({'id': p.id, 'name': p.name, 'title': p.title, 'client': p.partner_id.name,
                          'stage': dict(STAGES)[p.stage], 'delay': p.delay_days,
                          'progress': round(p.progress_pct, 1),
                          'margin': round(p.margin_pct, 1) if show_money and p.executed_value else None,
                          'blocker': (p.blocker or '').split('\n')[0].lstrip('- ') if p.blocker else ''})
        overrides = sum(projects.mapped('override_count'))
        return {'rows': rows, 'funnel': funnel, 'watch': watch, 'show_money': show_money,
                'user': user.name, 'company': env.company.name, 'overrides': overrides,
                'today': today.strftime('%d %b %Y')}
