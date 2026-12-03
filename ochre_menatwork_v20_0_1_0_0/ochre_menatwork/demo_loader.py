"""Men At Work Engineers demo scenario: one working year of an MEP contractor in Rajasthan.

Every record is moved through the same button methods a user presses, so the gates are proven while loading.
Dates are relative to today. Load, Reload and Remove are idempotent.
"""
import logging
from datetime import datetime, time, timedelta

from dateutil.relativedelta import relativedelta
from odoo import fields

from .hooks import gstin

_logger = logging.getLogger(__name__)

TRACKED = ['res.partner', 'product.supplierinfo', 'crm.lead', 'sale.order', 'mw.project', 'project.project',
           'purchase.order', 'mw.ra.bill', 'account.move', 'account.payment', 'mw.asset', 'mw.ticket', 'mw.amc',
           'mw.site.expense', 'mw.guarantee', 'mw.hindrance', 'mw.submittal', 'mw.site.log']

CUSTOMERS = [
    ('thar', 'Thar Infotech Park Pvt Ltd', 'Jaipur', 'AAGCT4410K'),
    ('ranakpur', 'Ranakpur Hills Resorts Pvt Ltd', 'Sadri', 'AAICR2207M'),
    ('arogya', 'Arogya Multispeciality Hospital LLP', 'Jaipur', 'AAQFA6614H'),
    ('vidya', 'Vidyasthali Education Society', 'Udaipur', 'AAATV3381E'),
    ('sawai', 'Sawai Heritage Hotels Pvt Ltd', 'Jaipur', 'AAKCS5172P'),
    ('mewar', 'Mewar Weaving Mills Ltd', 'Bhilwara', 'AACCM8890Q'),
    ('neemrana', 'Neemrana Precision Components Ltd', 'Neemrana', 'AADCN1146R'),
    ('desert', 'Desert Rose Realty Pvt Ltd', 'Jodhpur', 'AAHCD7023L'),
    ('amber', 'Amber Greens Developers LLP', 'Jaipur', 'AAWFA2058J'),
    ('chambal', 'Chambal Knowledge Park Trust', 'Kota', 'AAATC9364B'),
    ('nagaur', 'Nagaur Minerals and Cement Ltd', 'Nagaur', 'AABCN4471D'),
    ('sikar', 'Shekhawati Medical Education Trust', 'Sikar', 'AAATS6650G'),
    ('kishangarh', 'Kishangarh Stone Exports Pvt Ltd', 'Kishangarh', 'AAGCK3315F'),
    ('diagnostics', 'Pink City Diagnostics Pvt Ltd', 'Jaipur', 'AAJCP8842N'),
    ('pushkar', 'Pushkar Lakeview Hospitality Pvt Ltd', 'Pushkar', 'AAKCP1907S'),
    ('bhiwadi', 'Bhiwadi Warehousing Park Pvt Ltd', 'Bhiwadi', 'AAFCB5526T'),
    ('jodhpoly', 'Marwar Technical Education Society', 'Jodhpur', 'AAATM7718U'),
]
CONSULTANTS = [
    ('vastu', 'Studio Vastu MEP Consultants', 'Jaipur', '08', 'base.state_in_rj', 'AAPFS2231C'),
    ('kalpana', 'Kalpana PMC Services Pvt Ltd', 'New Delhi', '07', 'base.state_in_dl', 'AAKCK6129D'),
]
VENDORS = [
    ('v_switchgear', 'Rajputana Switchgear Traders', 'Jaipur', '08', 'base.state_in_rj', 'AAPFR4512A'),
    ('v_aravali', 'Aravali Power Systems Pvt Ltd', 'Jodhpur', '08', 'base.state_in_rj', 'AACCA7741B'),
    ('v_cables', 'Shekhawati Cables and Wires', 'Jaipur', '08', 'base.state_in_rj', 'AAPFS3390C'),
    ('v_pinkcity', 'Pink City Electricals', 'Jaipur', '08', 'base.state_in_rj', 'AAPFP1184D'),
    ('v_coolair', 'Coolair HVAC Distributors Pvt Ltd', 'Ahmedabad', '24', 'base.state_in_gj', 'AACCC5528E'),
    ('v_hadoti', 'Hadoti Duct Fabricators', 'Kota', '08', 'base.state_in_rj', 'AAPFH6672F'),
    ('v_agni', 'Agnirakshak Fire Equipment Pvt Ltd', 'New Delhi', '07', 'base.state_in_dl', 'AACCA9013G'),
    ('v_ganga', 'Ganga Pipes and Fittings', 'Jaipur', '08', 'base.state_in_rj', 'AAPFG2245H'),
    ('v_securenet', 'Securenet Systems Pvt Ltd', 'Gurugram', '06', 'base.state_in_hr', 'AACCS8836J'),
    ('v_labour', 'Marudhar Labour Contractors', 'Jaipur', '08', 'base.state_in_rj', 'AAPFM5507K'),
]
VENDOR_OF = {
    'ELE-HTP': 'v_switchgear', 'ELE-MLT': 'v_switchgear', 'ELE-APF': 'v_switchgear', 'ELE-TRF': 'v_aravali', 'ELE-DG': 'v_aravali',
    'ELE-CBL': 'v_cables', 'ELE-TRY': 'v_pinkcity', 'ELE-PNT': 'v_pinkcity', 'ELE-ERT': 'v_pinkcity', 'ELE-LED': 'v_pinkcity',
    'HVAC-CHL': 'v_coolair', 'HVAC-VRV': 'v_coolair', 'HVAC-IDU': 'v_coolair', 'HVAC-AHU': 'v_coolair', 'HVAC-CT': 'v_coolair',
    'HVAC-DCT': 'v_hadoti', 'HVAC-CHW': 'v_ganga', 'FIRE-PMP': 'v_agni', 'FIRE-SPK': 'v_agni', 'FIRE-PIP': 'v_ganga',
    'FIRE-FAP': 'v_agni', 'FIRE-SMK': 'v_agni', 'FIRE-EXT': 'v_agni', 'FIRE-HYD': 'v_agni', 'PLB-CPV': 'v_ganga',
    'PLB-STP': 'v_ganga', 'PLB-HPS': 'v_ganga', 'PLB-SAN': 'v_ganga', 'LV-CAM': 'v_securenet', 'LV-NVR': 'v_securenet',
    'LV-ACS': 'v_securenet', 'LV-PA': 'v_securenet', 'LV-NET': 'v_securenet', 'IBMS-DDC': 'v_securenet', 'IBMS-INT': 'v_securenet',
}

STAGE_ORDER = ['wo', 'mobilise', 'design', 'execution', 'testing', 'statutory', 'handover', 'dlp', 'closed']

# key, customer, title, city, type, services, area sq ft, sales login, site engineer, target stage,
# work order days ago, planned completion offset (days from today), consultant
PROJECTS = [
    ('P01', 'thar', 'Thar Infotech Park, Tower B', 'Jaipur', 'corporate', ['ELE', 'HVAC', 'FIRE', 'LV', 'IBMS'], 85000, 'ankit', None, 'wo', 3, 300, 'vastu'),
    ('P02', 'ranakpur', 'Ranakpur Hills Resort, 64 keys', 'Sadri', 'hotel', ['ELE', 'HVAC', 'FIRE', 'PLB'], 60000, 'pooja', 'arjun', 'mobilise', 26, 270, 'kalpana'),
    ('P03', 'arogya', 'Arogya Multispeciality Hospital, 200 beds', 'Jaipur', 'hospital', ['ELE', 'HVAC', 'FIRE', 'PLB', 'LV'], 110000, 'ankit', 'deepak', 'design', 64, 240, 'vastu'),
    ('P04', 'vidya', 'Vidyasthali International School, Blocks A and B', 'Udaipur', 'educational', ['ELE', 'FIRE', 'PLB', 'LV'], 70000, 'pooja', 'arjun', 'design', 70, 200, 'vastu'),
    ('P05', 'sawai', 'Sawai Heritage Hotel, Civil Lines', 'Jaipur', 'hotel', ['ELE', 'HVAC', 'FIRE', 'PLB', 'LV', 'IBMS'], 140000, 'ankit', 'deepak', 'execution', 230, 60, 'kalpana'),
    ('P06', 'mewar', 'Mewar Weaving Mills, Spinning Unit 3', 'Bhilwara', 'industrial', ['ELE', 'FIRE', 'PLB'], 180000, 'pooja', 'rohit', 'execution', 290, -12, 'kalpana'),
    ('P07', 'neemrana', 'Neemrana Precision Components, Plant 2', 'Neemrana', 'industrial', ['ELE', 'HVAC', 'FIRE'], 95000, 'ankit', 'rohit', 'testing', 260, 10, 'kalpana'),
    ('P08', 'desert', 'Desert Rose Mall', 'Jodhpur', 'residential', ['ELE', 'HVAC', 'FIRE', 'PLB', 'LV'], 160000, 'pooja', 'deepak', 'statutory', 330, -5, 'vastu'),
    ('P09', 'amber', 'Amber Greens Residences, Towers 1 to 3', 'Jaipur', 'residential', ['ELE', 'FIRE', 'PLB', 'LV'], 130000, 'ankit', 'arjun', 'handover', 360, -20, 'vastu'),
    ('P10', 'chambal', 'Chambal Knowledge Park, Academic Block', 'Kota', 'educational', ['ELE', 'HVAC', 'FIRE', 'PLB'], 90000, 'pooja', 'rohit', 'dlp', 640, -340, 'vastu'),
    ('P11', 'nagaur', 'Nagaur Cement Works, Packing Plant', 'Nagaur', 'industrial', ['ELE', 'FIRE'], 75000, 'ankit', 'rohit', 'closed', 760, -460, 'kalpana'),
    ('P12', 'sikar', 'Shekhawati Medical College and Hospital', 'Sikar', 'hospital', ['ELE', 'HVAC', 'FIRE', 'PLB', 'LV'], 150000, 'pooja', 'deepak', 'execution', 170, 190, 'kalpana'),
]


def is_loaded(env):
    return bool(env['mw.demo.record'].sudo().search_count([]))


class Demo:
    def __init__(self, env, users):
        self.root = env
        self.U = users
        self.env = env(user=users['ravi'].id, su=True)
        self.today = fields.Date.context_today(self.env['res.users'])
        self.P = {}
        self.svc = {s.code: s for s in self.env['mw.service'].search([])}
        self.prod = {p.default_code: p for p in self.env['product.product'].search([('default_code', '!=', False)])}
        self.bank = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        self.proj = {}
        self.waiting = []
        self.n = 0

    # ---------------------------------------------------------------- helpers
    def as_(self, login, su=True):
        return self.root(user=self.U[login].id, su=su)

    def d(self, days):
        return self.today - timedelta(days=days)

    def dt(self, days, hour=11):
        return datetime.combine(self.d(days), time(hour, 0))

    def seq(self):
        self.n += 1
        return self.n

    # ---------------------------------------------------------------- masters
    def partners(self):
        Partner = self.env['res.partner'].with_context(default_lang=self.env.company.partner_id.lang or 'en_US')
        india = self.env.ref('base.in')
        rj = self.env.ref('base.state_in_rj')
        for i, (key, name, city, pan) in enumerate(CUSTOMERS):
            self.P[key] = Partner.create({
                'name': name, 'is_company': True, 'city': city, 'state_id': rj.id, 'country_id': india.id,
                'street': 'Demo address %d' % (i + 1), 'email': '%s@example.com' % key, 'phone': '+91 00000 3%04d' % i,
                'vat': gstin('08', pan), 'customer_rank': 1})
            Partner.create({'name': 'Accounts, %s' % name.split()[0], 'parent_id': self.P[key].id, 'type': 'invoice',
                            'email': 'accounts.%s@example.com' % key})
        for i, (key, name, city, sc, sx, pan) in enumerate(CONSULTANTS + VENDORS):
            self.P[key] = Partner.create({
                'name': name, 'is_company': True, 'city': city, 'state_id': self.env.ref(sx).id, 'country_id': india.id,
                'street': 'Demo address %d' % (50 + i), 'email': '%s@example.com' % key, 'phone': '+91 00000 4%04d' % i,
                'vat': gstin(sc, pan), 'supplier_rank': 1 if key.startswith('v_') else 0})
        Info = self.env['product.supplierinfo']
        for code, vkey in VENDOR_OF.items():
            p = self.prod.get(code)
            if not p:
                continue
            Info.create({'partner_id': self.P[vkey].id, 'product_tmpl_id': p.product_tmpl_id.id,
                         'price': round(p.standard_price * 0.80), 'delay': 45 if p.mw_long_lead else 10})
        # the cheapest cable source, written into the history: lowest rate, late every time
        Info.create({'partner_id': self.P['v_pinkcity'].id, 'product_tmpl_id': self.prod['ELE-CBL'].product_tmpl_id.id,
                     'price': round(self.prod['ELE-CBL'].standard_price * 0.84), 'delay': 7, 'sequence': 20})
        for code in ('LAB-ELE', 'LAB-HVAC', 'LAB-FIRE', 'LAB-PLB'):
            Info.create({'partner_id': self.P['v_labour'].id, 'product_tmpl_id': self.prod[code].product_tmpl_id.id, 'price': 0})

    # ---------------------------------------------------------------- project building blocks
    def make_project(self, spec):
        key, ckey, title, city, ptype, services, area, sales, se, target, wo_ago, end_off, cons = spec
        lead = self.env['crm.lead'].with_env(self.as_(sales)).create({
            'name': title, 'type': 'opportunity', 'partner_id': self.P[ckey].id, 'user_id': self.U[sales].id,
            'mw_project_type': ptype, 'mw_area_sqft': area, 'mw_site_city': city,
            'mw_service_ids': [(6, 0, [self.svc[s].id for s in services])],
            'mw_consultant_id': self.P[cons].id,
        })
        lead.action_mw_estimate_to_revenue()
        act = lead.with_env(self.as_(sales, su=False)).action_mw_create_boq_quote()
        so = self.env['sale.order'].browse(act['res_id'])
        so.client_order_ref = 'WO/%s/%s' % (ckey.upper()[:4], 1000 + int(key[1:]) * 37)
        so.with_env(self.as_('mahesh', su=False)).action_confirm()
        lead.action_set_won()
        p = so.mw_project_ids
        so.write({'date_order': self.dt(wo_ago + 12)})
        p.write({
            'wo_number': so.client_order_ref if target != 'wo' or True else False,
            'wo_date': self.d(wo_ago), 'project_manager_id': self.U['suresh'].id,
            'site_engineer_id': self.U[se].id if se else False,
            'planned_end': self.today + timedelta(days=end_off),
            'needs_ceig': 'ELE' in services and area >= 80000,
            'stage_since': self.d(wo_ago),
        })
        if se:
            p.project_id.task_ids.write({'user_ids': [(6, 0, [self.U[se].id])]})
        p.project_id.user_id = self.U['suresh'].id
        p.message_ids.sudo().write({'date': self.dt(wo_ago, 9)})
        self.proj[key] = p
        return p

    def move(self, p, login='suresh', days_ago=None):
        p.with_env(self.as_(login, su=False)).action_next_stage()
        if days_ago is not None:
            p.stage_since = self.d(days_ago)
            if p.stage == 'execution':
                p.start_date = self.d(days_ago)
            msg = p.message_ids.filtered(lambda m: 'Moved to' in str(m.body or ''))[:1]
            msg.sudo().write({'date': self.dt(days_ago, 10)})

    def mobilise(self, p, adv_ago, receive=True):
        g = self.env['mw.guarantee'].create({
            'project_id': p.id, 'kind': 'advance', 'number': 'BG/%s/%04d' % ('SBI' if self.seq() % 2 else 'HDFC', 4100 + self.n),
            'bank': 'State Bank of India, MI Road' if self.n % 2 else 'HDFC Bank, C-Scheme', 'amount': p.advance_amount,
            'issue_date': self.d(adv_ago + 3), 'expiry_date': self.d(adv_ago + 3) + relativedelta(months=12), 'state': 'to_submit'})
        g.with_env(self.as_('sunita', su=False)).action_submit()
        if receive:
            self.receipt(p, 'advance', p.advance_amount, adv_ago, 'UTR%s%06d' % ('N', 210000 + self.seq()))

    def receipt(self, p, kind, amount, days_ago, ref, bill=None):
        w = self.env['mw.receipt.wizard'].with_env(self.as_('sunita', su=False)).create({
            'project_id': p.id, 'receipt_type': kind, 'amount': round(amount, 2), 'date': self.d(days_ago),
            'reference': ref, 'journal_id': self.bank.id, 'ra_bill_id': bill.id if bill else False})
        w.action_confirm()

    def drawings(self, p, sub_ago, appr_after=12, pending=None, comments=None):
        """Shop drawing and make approval per service. pending: {service: days with consultant}."""
        pending = pending or {}
        comments = comments or {}
        S = self.env['mw.submittal']
        for s in p.service_ids:
            for kind, label in (('shop', '%s shop drawings, all floors' % s.name), ('material', '%s makes and models' % s.name)):
                rec = S.create({'project_id': p.id, 'service_id': s.id, 'kind': kind, 'name': label,
                                'drawing_no': '%s-%s-%s-%02d' % (p.name.split('/')[-1], s.code, kind[:2].upper(), self.seq() % 90),
                                'make': {'ELE': 'L&T / Schneider / Polycab', 'HVAC': 'Daikin / Carrier / Zeco', 'FIRE': 'Kirloskar / Notifier / HD Fire',
                                         'PLB': 'Astral / Jaquar / Grundfos', 'LV': 'Hikvision / HID / Bosch', 'IBMS': 'Honeywell / Siemens'}.get(s.code)
                                if kind == 'material' else False})
                rec.with_env(self.as_('neha', su=False)).action_submit()
                if kind == 'shop' and s.code in comments:
                    rec.write({'submitted_on': self.d(comments[s.code] + 16)})
                    rec.with_env(self.as_('neha', su=False)).action_comments()
                    rec.consultant_remarks = 'Revise riser layout as per revised architectural plan. Show sleeve sizes.'
                    rec.with_env(self.as_('neha', su=False)).action_submit()
                    rec.submitted_on = self.d(comments[s.code])
                    continue
                if kind == 'shop' and s.code in pending:
                    rec.submitted_on = self.d(pending[s.code])
                    continue
                rec.with_env(self.as_('vikas', su=False)).action_approve()
                rec.write({'submitted_on': self.d(sub_ago), 'approved_on': self.d(sub_ago - appr_after)})

    def readiness(self, p, skip=()):
        for c in p.readiness_line_ids:
            if c.name in skip:
                continue
            c.with_env(self.as_(p.site_engineer_id.login)).write({'done': True})

    def purchase(self, p, which='all', order_ago=0, receive=True, need_by_off=None, late_codes=(), price_up=None, hold=False):
        """Raise RFQs from project materials as Purchase, confirm and approve as per limits, receive."""
        lines = p.material_line_ids.filtered(lambda m: not m.purchase_line_id)
        if which == 'long':
            lines = lines.filtered('long_lead')
        elif isinstance(which, (list, tuple)):
            lines = lines.filtered(lambda m: m.product_id.default_code in which)
        if not lines:
            return self.env['purchase.order']
        for m in lines:
            m.need_by = self.today + timedelta(days=need_by_off if need_by_off is not None else -order_ago + 40)
        act = lines.with_env(self.as_('kapil', su=False)).action_create_rfq()
        orders = self.env['purchase.order'].browse(act.get('res_id') or []) if act.get('res_id') else \
            self.env['purchase.order'].search(act['domain'])
        for po in orders:
            if price_up:
                for l in po.order_line:
                    if l.product_id.default_code in price_up:
                        l.price_unit = round(l.price_unit * price_up[l.product_id.default_code])
            self.confirm_po(po, hold=hold)
            if po.state == 'purchase':
                po.write({'date_order': self.dt(order_ago), 'date_approve': self.dt(order_ago)})
                late = any(l.product_id.default_code in late_codes for l in po.order_line)
                if receive and not late:
                    self.receive(po, max(0, order_ago - (25 if po.partner_id == self.P['v_cables'] else 12)))
        return orders

    def confirm_po(self, po, hold=False):
        po.with_env(self.as_('kapil', su=False)).button_confirm()
        if po.state == 'to approve' and not hold:
            approver = 'ravi' if po._mw_needs_director() else 'manoj'
            po.with_env(self.as_(approver, su=False)).button_approve()

    def receive(self, po, days_ago):
        for pick in po.picking_ids.filtered(lambda x: x.state not in ('done', 'cancel')):
            for mv in pick.move_ids:
                mv.quantity = mv.product_uom_qty
                mv.picked = True
            res = pick.with_context(skip_backorder=True, cancel_backorder=True).button_validate()
            if isinstance(res, dict) and res.get('res_model'):
                wiz = self.env[res['res_model']].with_context(res.get('context', {})).create({})
                if hasattr(wiz, 'process'):
                    wiz.process()
            pick.date_done = self.dt(days_ago)

    def labour_po(self, p, order_ago, hold=False, share=1.0):
        rows = []
        for s in p.service_ids:
            code = {'ELE': 'LAB-ELE', 'HVAC': 'LAB-HVAC', 'FIRE': 'LAB-FIRE', 'PLB': 'LAB-PLB'}.get(s.code)
            if not code:
                continue
            budget = sum(l.qty * l.cost_rate for l in p.boq_line_ids if l.service_id == s) * 0.20 * share
            rows.append((0, 0, {'product_id': self.prod[code].id, 'product_qty': 1, 'price_unit': round(budget, -3),
                                'name': '%s, %s' % (self.prod[code].name, p.title)}))
        if not rows:
            return False
        po = self.env['purchase.order'].with_env(self.as_('kapil')).create({
            'partner_id': self.P['v_labour'].id, 'mw_project_id': p.id, 'origin': p.name, 'order_line': rows})
        self.confirm_po(po, hold=hold)
        if po.state == 'purchase':
            po.write({'date_order': self.dt(order_ago), 'date_approve': self.dt(order_ago)})
        return po

    def bill(self, p, cum, date_ago, upto='paid', cut=0.0, final=False, cert_days=10, pay_days=30, pay_ratio=1.0):
        b = self.env['mw.ra.bill'].with_env(self.as_('priya')).create({
            'project_id': p.id, 'date': self.d(date_ago), 'period_to': self.d(date_ago + 2), 'is_final': final})
        b.action_fill_lines()
        for l in b.line_ids:
            target = l.boq_line_id.qty * cum
            this = target - l.prev_qty
            this = round(this) if l.boq_line_id.qty >= 20 else round(this, 2)
            l.this_qty = max(0.0, this)
        b.line_ids.filtered(lambda l: not l.this_qty).unlink()
        if upto == 'draft':
            return b
        b.with_env(self.as_('rajesh', su=False)).action_check()
        if upto == 'checked':
            return b
        b.action_submit()
        b.submitted_on = self.d(date_ago - 1)
        if upto == 'submitted':
            return b
        if cut:
            for l in b.line_ids:
                l.certified_qty = round(l.this_qty * (1 - cut), 2)
        b.certified_ref = 'PMC/CERT/%s/%02d' % (p.name.split('/')[-1], b.bill_no)
        b.action_certify()
        b.certified_on = self.d(date_ago - cert_days)
        if upto == 'certified':
            return b
        b.with_context(mw_invoice_date=self.d(date_ago - cert_days - 2)).action_invoice()
        if upto == 'invoiced':
            return b
        self.receipt(p, 'ra_bill', b.net_payable * pay_ratio, date_ago - cert_days - pay_days,
                     'UTR%s%06d' % ('H', 300000 + self.seq()), bill=b)
        return b

    def tests(self, p, fail=None):
        fail = fail or {}
        for c in p.testing_line_ids:
            t = c.test_type or 'none'
            vals = {'witness': 'PMC engineer', 'location': c.location or ''}
            if t == 'none':
                vals['done'] = True
            elif c.name in fail:
                vals['reading'] = fail[c.name]
            else:
                vals['reading'] = {'earth': 0.6, 'ir': 450.0, 'hydro': c.limit + 0.5, 'temp': 6.8, 'flow': c.limit + 60}.get(t, c.limit)
            c.with_env(self.as_(p.site_engineer_id.login)).write(vals)

    def handover_docs(self, p, cert_ago):
        p.write({'completion_cert_no': 'CC/%s/%s' % (p.partner_id.name.split()[0].upper(), 200 + self.seq()),
                 'completion_cert_date': self.d(cert_ago), 'as_built_submitted': True, 'om_manual_submitted': True})
        p.handover_line_ids.write({'done': True})

    def site_logs(self, p, days=5, work=None):
        work = work or ['Cable laying on floor %d', 'Ducting and supports on floor %d', 'Sprinkler piping on floor %d',
                        'Panel erection and termination, floor %d', 'Testing of risers up to floor %d']
        for i in range(days):
            self.env['mw.site.log'].with_env(self.as_(p.site_engineer_id.login)).create({
                'project_id': p.id, 'date': self.d(i), 'user_id': p.site_engineer_id.id,
                'manpower_own': 4 + (i % 3), 'manpower_sub': 22 + (i * 3) % 9, 'subcontractor_id': self.P['v_labour'].id,
                'work_done': work[i % len(work)] % (i + 2)})

    def expense(self, p, name, amount, ago, cat='local', approve=True, login=None):
        login = login or p.site_engineer_id.login
        e = self.env['mw.site.expense'].with_env(self.as_(login)).create({
            'project_id': p.id, 'name': name, 'amount': amount, 'date': self.d(ago), 'category': cat})
        e.action_submit()
        if approve:
            e.with_env(self.as_('suresh' if amount <= 25000 else 'ravi', su=False)).action_approve()
        return e

    def perf_bg(self, p, issue_ago, months=24, pct=10.0, state='submitted', expiry=None):
        g = self.env['mw.guarantee'].create({
            'project_id': p.id, 'kind': 'performance', 'number': 'PBG/%s/%04d' % ('SBI' if self.seq() % 2 else 'ICICI', 5200 + self.n),
            'bank': 'State Bank of India, MI Road' if self.n % 2 else 'ICICI Bank, Tonk Road',
            'amount': round(p.contract_value * pct / 100.0, -3), 'issue_date': self.d(issue_ago),
            'expiry_date': expiry or (self.d(issue_ago) + relativedelta(months=months)), 'state': 'to_submit'})
        g.with_env(self.as_('sunita', su=False)).action_submit()
        if state == 'returned':
            g.with_env(self.as_('sunita', su=False)).action_return()
        return g

    def return_advance_bg(self, p):
        for g in p.guarantee_ids.filtered(lambda g: g.kind == 'advance' and g.state == 'submitted'):
            g.with_env(self.as_('sunita', su=False)).action_return()

    def close_activities(self, records):
        for r in records:
            r.activity_ids.action_feedback('Done in the demo history')

    # ---------------------------------------------------------------- scenario
    def run(self):
        self.partners()
        for spec in PROJECTS:
            self.make_project(spec)
        self.p01(); self.p02(); self.p03(); self.p04(); self.p05(); self.p06()
        self.p07(); self.p08(); self.p09(); self.p10(); self.p11(); self.p12()
        self.pipeline()
        self.service()
        self.finish()

    def p01(self):
        p = self.proj['P01']
        p.write({'site_engineer_id': False, 'stage_since': self.d(3)})
        self.waiting.append(('Projects Head (suresh)', p.name, 'Assign a site engineer and move the new Thar work order to Mobilisation.'))

    def p02(self):
        p = self.proj['P02']
        self.move(p, days_ago=21)
        self.mobilise(p, 21, receive=False)
        p.activity_schedule('mail.mail_activity_data_todo', user_id=self.U['sunita'].id,
                            date_deadline=self.d(7), summary='Follow up mobilisation advance with Ranakpur Hills')

    def p03(self):
        p = self.proj['P03']
        self.move(p, days_ago=60)
        self.mobilise(p, 52)
        self.move(p, days_ago=48)
        self.drawings(p, 40, appr_after=23, pending={'HVAC': 23}, comments={'FIRE': 9})
        self.readiness(p)
        self.purchase(p, ['HVAC-CHL', 'ELE-DG'], order_ago=20, receive=False, need_by_off=70)
        # transformer not yet on order: shows on the gate

    def p04(self):
        p = self.proj['P04']
        self.move(p, days_ago=66)
        self.mobilise(p, 58)
        self.move(p, days_ago=50)
        self.drawings(p, 45, appr_after=12)
        self.readiness(p, skip=('Civil front handed over: slab, walls and shafts',))
        self.purchase(p, 'long', order_ago=30, receive=False, need_by_off=30)
        h = self.env['mw.hindrance'].with_env(self.as_('arjun')).create({
            'project_id': p.id, 'name': 'Block B roof slab not cast, shafts and sleeves not open', 'severity': 'major',
            'responsible': 'civil', 'raised_on': self.d(18), 'wasted_cost': 38000, 'letter_sent': True})
        self.expense(p, 'Idle labour, 14 men for 2 days, Block B front not ready', 38000, 16, cat='idle')
        self.waiting.append(('Site engineer (arjun)', p.name, 'Print the site readiness letter: front not ready, idle cost claimed.'))

    def p05(self):
        p = self.proj['P05']
        self.move(p, days_ago=225)
        self.mobilise(p, 218)
        self.move(p, days_ago=205)
        self.drawings(p, 200, appr_after=14)
        self.readiness(p)
        self.purchase(p, [c for c in VENDOR_OF if c != 'HVAC-CHL' and c != 'HVAC-CT'], order_ago=190, need_by_off=-150)
        self.purchase(p, ['HVAC-CHL', 'HVAC-CT'], order_ago=150, receive=False, need_by_off=-20,
                      late_codes=('HVAC-CHL', 'HVAC-CT'), price_up={'HVAC-CHL': 1.30})
        for m in p.material_line_ids.filtered(lambda m: m.product_id.default_code in ('HVAC-CHL', 'HVAC-CT')):
            m.purchase_line_id.date_planned = self.dt(10)
        self.move(p, days_ago=185)
        lab = self.labour_po(p, 185, share=1.6)
        lab.message_post(body='Labour rates revised after the interior redesign: false ceiling and shaft work redone on floors 2 to 5.')
        self.perf_bg(p, 200)
        self.bill(p, 0.22, 130, 'paid', pay_days=34)
        self.bill(p, 0.45, 88, 'invoiced', cert_days=12)
        b3 = self.bill(p, 0.62, 26, 'submitted')
        self.site_logs(p)
        self.expense(p, 'Chiller vendor follow-up visit to Ahmedabad', 14500, 12, cat='travel')
        p.message_post(body='Coolair confirms chiller dispatch slipped. Promised date passed, not shipped.')
        self.waiting.append(('Billing (priya)', b3.name, 'Client certified, then Raise tax invoice. Watch Cash blocked move on the Control Room.'))
        rb = p.ra_bill_ids.filtered(lambda b: b.bill_no == 2)
        self.waiting.append(('Accounts (sunita)', rb.name, 'Record receipt of the overdue RA-02.'))

    def p06(self):
        p = self.proj['P06']
        self.move(p, days_ago=285)
        self.mobilise(p, 278)
        self.move(p, days_ago=265)
        self.drawings(p, 262, appr_after=10)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=255, need_by_off=-215)
        self.move(p, days_ago=245)
        self.labour_po(p, 245)
        self.perf_bg(p, 262)
        # Mewar cuts every certificate by about 5 percent
        self.bill(p, 0.18, 210, 'paid', cut=0.05, pay_days=28)
        self.bill(p, 0.38, 165, 'paid', cut=0.06, pay_days=30)
        self.bill(p, 0.58, 118, 'paid', cut=0.04, pay_days=26)
        self.bill(p, 0.80, 64, 'paid', cut=0.05, pay_days=31)
        b5 = self.bill(p, 0.92, 6, 'draft')
        cable = b5.line_ids.filtered(lambda l: l.boq_line_id.product_id.default_code == 'ELE-CBL')
        if cable:
            cable.this_qty = round(cable.boq_line_id.qty * 1.12 - cable.prev_qty)
        # extra cable bought for the revised route
        extra = self.env['purchase.order'].with_env(self.as_('kapil')).create({
            'partner_id': self.P['v_cables'].id, 'mw_project_id': p.id, 'origin': p.name + ' revised cable route',
            'order_line': [(0, 0, {'product_id': self.prod['ELE-CBL'].id, 'product_qty': round(cable.boq_line_id.qty * 0.12) if cable else 100,
                                   'price_unit': round(self.prod['ELE-CBL'].standard_price * 0.80)})]})
        self.confirm_po(extra)
        self.receive(extra, 20)
        self.env['mw.hindrance'].with_env(self.as_('rohit')).create({
            'project_id': p.id, 'name': 'HT shutdown for tap-off not given by client, transformer charging held', 'severity': 'critical',
            'responsible': 'client', 'raised_on': self.d(9), 'letter_sent': True})
        self.site_logs(p, 4, ['Cable termination at MLT panel, bay %d', 'Sprinkler flushing, zone %d', 'Waiting for HT shutdown, team on other fronts (%d)'])
        self.waiting.append(('Director (ravi), then Accounts Head (rajesh)', b5.name,
                             'Cable 12% over BOQ: Approve variation, then Check. Priya cannot check her own bill.'))

    def p07(self):
        p = self.proj['P07']
        self.move(p, days_ago=255)
        self.mobilise(p, 248)
        self.move(p, days_ago=236)
        self.drawings(p, 232, appr_after=11)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=225, need_by_off=-185)
        self.move(p, days_ago=215)
        self.labour_po(p, 215)
        self.perf_bg(p, 230)
        self.bill(p, 0.25, 180, 'paid', pay_days=29)
        self.bill(p, 0.50, 135, 'paid', pay_days=30)
        self.bill(p, 0.75, 90, 'paid', pay_days=27)
        self.bill(p, 0.96, 34, 'invoiced', cert_days=9)
        self.move(p, 'rohit', days_ago=14)
        self.tests(p, fail={'Earth pit resistance, LT panel body pit': 2.4})
        self.waiting.append(('Site engineer (rohit)', p.name, 'Earth pit 2 read 2.4 ohm. Enter 0.8 after re-treatment, then move to Statutory.'))

    def p08(self):
        p = self.proj['P08']
        self.move(p, days_ago=325)
        self.mobilise(p, 318)
        self.move(p, days_ago=305)
        self.drawings(p, 300, appr_after=15)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=295, need_by_off=-255)
        self.move(p, days_ago=285)
        self.labour_po(p, 285)
        self.perf_bg(p, 300)
        # Desert Rose pays about 50 days after invoice
        self.bill(p, 0.20, 250, 'paid', pay_days=52)
        self.bill(p, 0.42, 200, 'paid', pay_days=49)
        self.bill(p, 0.66, 150, 'paid', pay_days=55)
        self.bill(p, 0.86, 100, 'paid', pay_days=51)
        self.bill(p, 0.97, 52, 'invoiced', cert_days=10)
        self.move(p, 'deepak', days_ago=44)
        self.tests(p)
        self.move(p, 'deepak', days_ago=36)
        p.write({'fire_noc_applied': self.d(34), 'ceig_no': 'CEIG/JDH/2026/%d' % (700 + self.seq()), 'ceig_date': self.d(20)})
        self.waiting.append(('Director (ravi)', p.name, 'Try the Director override: Fire NOC cannot be overridden. Handover waits.'))

    def p09(self):
        p = self.proj['P09']
        self.move(p, days_ago=355)
        self.mobilise(p, 348)
        self.move(p, days_ago=335)
        self.drawings(p, 330, appr_after=12)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=325, need_by_off=-285)
        self.move(p, days_ago=315)
        self.labour_po(p, 315)
        self.perf_bg(p, 330)
        self.bill(p, 0.24, 280, 'paid', pay_days=30)
        self.bill(p, 0.50, 225, 'paid', pay_days=33)
        self.bill(p, 0.74, 170, 'paid', pay_days=28)
        self.bill(p, 0.96, 110, 'paid', pay_days=30)
        self.move(p, 'arjun', days_ago=80)
        self.tests(p)
        self.move(p, 'arjun', days_ago=60)
        p.write({'fire_noc_applied': self.d(58), 'fire_noc_no': 'RJ/FIRE/JPR/2026/%d' % (3100 + self.seq()), 'fire_noc_date': self.d(30),
                 'ceig_no': 'CEIG/JPR/2026/%d' % (500 + self.seq()), 'ceig_date': self.d(40)})
        self.move(p, days_ago=28)
        self.bill(p, 1.0, 24, 'invoiced', final=True, cert_days=8)
        self.return_advance_bg(p)
        p.write({'completion_cert_no': 'CC/AMBER/%d' % (200 + self.seq()), 'completion_cert_date': self.d(15), 'om_manual_submitted': True})
        p.handover_line_ids.filtered(lambda c: 'trained' not in c.name).write({'done': True})

    def p10(self):
        p = self.proj['P10']
        self.move(p, days_ago=635)
        self.mobilise(p, 628)
        self.move(p, days_ago=615)
        self.drawings(p, 610, appr_after=13)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=600, need_by_off=-560)
        self.move(p, days_ago=590)
        self.labour_po(p, 590)
        self.bill(p, 0.25, 540, 'paid', pay_days=30)
        self.bill(p, 0.55, 480, 'paid', pay_days=29)
        self.bill(p, 0.80, 420, 'paid', pay_days=31)
        self.bill(p, 0.97, 380, 'paid', pay_days=30)
        self.move(p, 'rohit', days_ago=365)
        self.tests(p)
        self.move(p, 'rohit', days_ago=352)
        p.write({'fire_noc_applied': self.d(350), 'fire_noc_no': 'RJ/FIRE/KOTA/2025/%d' % (900 + self.seq()), 'fire_noc_date': self.d(340),
                 'ceig_no': 'CEIG/KOTA/2025/%d' % (300 + self.seq()), 'ceig_date': self.d(342)})
        self.move(p, days_ago=338)
        self.bill(p, 1.0, 336, 'paid', final=True, pay_days=40)
        self.return_advance_bg(p)
        self.handover_docs(p, 337)
        self.move(p, days_ago=337)
        self.perf_bg(p, 340, expiry=self.today + timedelta(days=22))

    def p11(self):
        p = self.proj['P11']
        self.move(p, days_ago=755)
        self.mobilise(p, 748)
        self.move(p, days_ago=735)
        self.drawings(p, 730, appr_after=12)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=720, need_by_off=-680)
        self.move(p, days_ago=710)
        self.labour_po(p, 710)
        self.bill(p, 0.30, 660, 'paid', pay_days=30)
        self.bill(p, 0.65, 600, 'paid', pay_days=30)
        self.bill(p, 0.96, 520, 'paid', pay_days=30)
        self.move(p, 'rohit', days_ago=500)
        self.tests(p)
        self.move(p, 'rohit', days_ago=480)
        p.write({'fire_noc_applied': self.d(478), 'fire_noc_no': 'RJ/FIRE/NGR/2025/%d' % (400 + self.seq()), 'fire_noc_date': self.d(468),
                 'ceig_no': 'CEIG/NGR/2025/%d' % (100 + self.seq()), 'ceig_date': self.d(470)})
        self.move(p, days_ago=465)
        self.bill(p, 1.0, 463, 'paid', final=True, pay_days=30)
        self.return_advance_bg(p)
        self.handover_docs(p, 460)
        self.move(p, days_ago=460)
        g = self.perf_bg(p, 465, months=15)
        self.receipt(p, 'retention', p.retention_held, 80, 'UTRR%06d' % (400000 + self.seq()))
        g.with_env(self.as_('sunita', su=False)).action_return()
        self.move(p, 'rajesh', days_ago=75)

    def p12(self):
        p = self.proj['P12']
        self.move(p, days_ago=165)
        self.mobilise(p, 158)
        self.move(p, days_ago=146)
        self.drawings(p, 142, appr_after=13)
        self.readiness(p)
        self.purchase(p, 'all', order_ago=136, need_by_off=40)
        self.move(p, days_ago=128)
        self.perf_bg(p, 140)
        lab = self.labour_po(p, 0, hold=True, share=0.05)
        self.bill(p, 0.18, 70, 'paid', pay_days=30)
        self.bill(p, 0.40, 18, 'certified', cert_days=6)
        self.site_logs(p, 5)
        self.expense(p, 'Hired scissor lift, 3 days, OT ceiling work', 18500, 2, cat='local', approve=False)
        self.expense(p, 'Stay for commissioning team from Daikin, 6 nights', 42000, 1, cat='stay', approve=False)
        self.waiting.append(('Projects Head (suresh)', p.name, 'Approve the 18,500 rupee site expense. The 42,000 rupee one needs a Director.'))
        if lab:
            self.waiting.append(('Purchase Head (manoj)', lab.name, 'Approve the labour PO. Kapil raised it and cannot approve it himself.'))

    # ---------------------------------------------------------------- pipeline
    def pipeline(self):
        L = self.env['crm.lead']
        stages = self.env['crm.stage'].search([], order='sequence')
        st = {s.name: s for s in stages}

        def lead(key, title, ptype, services, area, sales, city, due=None, stage=None, cons='vastu'):
            ld = L.with_env(self.as_(sales)).create({
                'name': title, 'type': 'opportunity', 'partner_id': self.P[key].id, 'user_id': self.U[sales].id,
                'mw_project_type': ptype, 'mw_area_sqft': area, 'mw_site_city': city, 'mw_tender_due': due,
                'mw_service_ids': [(6, 0, [self.svc[s].id for s in services])], 'mw_consultant_id': self.P[cons].id})
            ld.action_mw_estimate_to_revenue()
            if stage and stage in st:
                ld.stage_id = st[stage].id
            return ld

        k = lead('kishangarh', 'Kishangarh Stone Exports, warehouse and office', 'industrial', ['ELE', 'FIRE', 'PLB'], 65000, 'ankit',
                 'Kishangarh', stage='Proposition')
        act = k.with_env(self.as_('ankit', su=False)).action_mw_create_boq_quote()
        so = self.env['sale.order'].browse(act['res_id'])
        so.order_line.write({'discount': 11.0})
        so.mw_margin_reason = 'Repeat client group, competitor quoted 9% lower. Strategic for marble cluster.'
        so.with_env(self.as_('ankit', su=False)).action_mw_request_margin_approval()
        self.waiting.append(('Director (ravi)', so.name, 'Quotation at %.1f%% margin, below the floor. Approve, then confirm: the project opens.'
                             % so.mw_margin_pct))

        dg = lead('diagnostics', 'Pink City Diagnostics Centre, Malviya Nagar', 'hospital', ['ELE', 'HVAC', 'FIRE', 'LV'], 38000, 'pooja',
                  'Jaipur', stage='Proposition', cons='kalpana')
        act = dg.with_env(self.as_('pooja', su=False)).action_mw_create_boq_quote()
        so2 = self.env['sale.order'].browse(act['res_id'])
        so2.order_line.write({'discount': 3.0})
        so2.action_quotation_sent() if hasattr(so2, 'action_quotation_sent') else so2.write({'state': 'sent'})
        so2.action_mw_new_revision()
        so2.action_mw_new_revision()

        lead('pushkar', 'Pushkar Lakeview Hotel, renovation of 40 rooms', 'hotel', ['ELE', 'HVAC', 'PLB'], 45000, 'ankit', 'Pushkar',
             due=self.today + timedelta(days=5), stage='Qualified')
        lead('bhiwadi', 'Bhiwadi Warehousing Park, Phase 1', 'industrial', ['ELE', 'FIRE'], 220000, 'pooja', 'Bhiwadi',
             due=self.today + timedelta(days=18), stage='New', cons='kalpana')
        lead('jodhpoly', 'Marwar Polytechnic, hostel block', 'educational', ['ELE', 'FIRE', 'PLB', 'LV'], 52000, 'ankit', 'Jodhpur',
             due=self.today + timedelta(days=3), stage='Qualified')

    # ---------------------------------------------------------------- service
    def service(self):
        T = self.env['mw.ticket']
        p10, p11 = self.proj['P10'], self.proj['P11']
        # AMC running at Nagaur, ends in 40 days
        amc = self.env['mw.amc'].with_env(self.as_('naveen')).create({
            'partner_id': p11.partner_id.id, 'project_id': p11.id, 'kind': 'comprehensive',
            'service_ids': [(6, 0, p11.service_ids.ids)], 'date_start': self.d(325), 'date_end': self.today + timedelta(days=40),
            'value': 420000, 'visits_per_year': 4})
        amc.with_env(self.as_('naveen', su=False)).action_start()
        for v in amc.visit_ids.filtered(lambda v: v.date < self.today)[:3]:
            v.write({'state': 'done', 'notes': 'Panels cleaned and torqued, DG run 30 minutes on load, extinguishers checked.'})
        # AMC offer for Chambal as warranty ends
        self.env['mw.amc'].with_env(self.as_('naveen')).create({
            'partner_id': p10.partner_id.id, 'project_id': p10.id, 'kind': 'labour',
            'service_ids': [(6, 0, p10.service_ids.filtered(lambda s: s.code in ('HVAC', 'FIRE')).ids)],
            'date_start': self.today + timedelta(days=25), 'date_end': self.today + timedelta(days=25) + relativedelta(years=1) - timedelta(days=1),
            'value': 360000, 'visits_per_year': 4})
        # assets: Nagaur extinguishers due for refill, DG
        for a in p11.asset_ids:
            if a.service_id.code == 'FIRE' and 'extinguisher' in a.name.lower():
                a.next_service_due = self.today + timedelta(days=9)
            elif a.next_service_due and a.next_service_due < self.today:
                a.next_service_due = self.today + timedelta(days=20 + a.id % 30)
        for a in p10.asset_ids:
            if a.next_service_due and a.next_service_due < self.today:
                a.next_service_due = self.today + timedelta(days=35 + a.id % 40)
        dg = p11.asset_ids.filtered(lambda a: a.product_id.default_code == 'ELE-DG')[:1]
        tech = self.env['hr.employee.public'].search([('name', '=', 'Gopal Regar')], limit=1)
        t1 = T.with_env(self.as_('naveen')).create({
            'subject': 'DG set not starting on mains failure, packing plant on hold', 'asset_id': dg.id, 'kind': 'breakdown',
            'priority': '0', 'opened_at': datetime.now() - timedelta(hours=9), 'user_id': self.U['sandeep'].id,
            'technician_id': tech.id, 'description': 'AMF panel not sending start command. Plant running on grid only.'})
        t1.with_env(self.as_('naveen', su=False)).action_assign()
        t1.with_env(self.as_('sandeep', su=False)).action_start()
        self.waiting.append(('Service engineer (sandeep)', t1.name, 'Critical DG breakdown past SLA. Write the resolution, Resolved, print the service report.'))
        vrv = p10.asset_ids.filtered(lambda a: a.product_id.default_code == 'HVAC-VRV')[:1]
        if vrv:
            t2 = T.with_env(self.as_('naveen')).create({
                'subject': 'Refrigerant leak on VRV outdoor unit, library wing', 'asset_id': vrv.id, 'kind': 'complaint',
                'priority': '1', 'opened_at': datetime.now() - timedelta(hours=20), 'user_id': self.U['sandeep'].id})
            t2.with_env(self.as_('naveen', su=False)).action_assign()
        # history: resolved tickets
        panel = p11.asset_ids.filtered(lambda a: a.product_id.default_code == 'ELE-MLT')[:1] or p11.asset_ids[:1]
        for i, (subj, kind, prio, ago, cause, res) in enumerate([
            ('ACB incomer tripping on load', 'breakdown', '1', 140, 'Loose busbar joint heating', 'Joint cleaned and torqued, thermography done'),
            ('Fire alarm panel showing earth fault', 'complaint', '2', 95, 'Moisture in junction box, loop 2', 'Box sealed, loop meggered'),
            ('Quarterly preventive service', 'preventive', '2', 60, 'Routine', 'All panels and DG serviced as per checklist'),
        ]):
            t = T.with_env(self.as_('naveen')).create({
                'subject': subj, 'asset_id': panel.id, 'kind': kind, 'priority': prio,
                'opened_at': datetime.now() - timedelta(days=ago), 'user_id': self.U['sandeep'].id,
                'root_cause': cause, 'resolution': res})
            t.with_env(self.as_('naveen', su=False)).action_assign()
            t.with_env(self.as_('sandeep', su=False)).action_resolve()
            t.write({'resolved_at': datetime.now() - timedelta(days=ago) + timedelta(hours=3 + i * 5)})
            t.with_env(self.as_('naveen', su=False)).action_close()
        # the daily job: refill tickets and the AMC renewal opportunity
        T._cron_daily()

    def finish(self):
        # activities the scenario already moved past
        acts = self.env['mail.activity'].search([('res_model', 'in', ('sale.order', 'mw.project', 'mw.ra.bill')),
                                                ('summary', 'not ilike', 'Approve margin'),
                                                ('summary', 'not ilike', 'mobilisation advance')])
        acts.unlink()


def load(env, users):
    if is_loaded(env) or env['mw.project'].sudo().search_count([]):
        return False
    before = {m: env[m].sudo().with_context(active_test=False).search([], order='id desc', limit=1).id or 0 for m in TRACKED}
    demo = Demo(env, users)
    demo.run()
    rows = []
    for m in TRACKED:
        new = env[m].sudo().with_context(active_test=False).search([('id', '>', before[m])])
        rows += [{'res_model': m, 'res_id': i} for i in new.ids]
    env['mw.demo.record'].sudo().create(rows)
    env['ir.config_parameter'].sudo().set_str('ochre_menatwork.demo_waiting', repr(demo.waiting))
    _logger.info('ochre_menatwork: demo scenario loaded, %d tracked records', len(rows))
    return True


def waiting_html(env):
    import ast
    raw = env['ir.config_parameter'].sudo().get_str('ochre_menatwork.demo_waiting') or '[]'
    try:
        items = ast.literal_eval(raw)
    except Exception:  # noqa: BLE001
        items = []
    if not items:
        return ''
    rows = ''.join('<tr><td style="padding:3px 10px 3px 0"><b>%s</b></td><td style="padding:3px 10px 3px 0">%s</td><td>%s</td></tr>' % (
        who, doc, what) for who, doc, what in items)
    return '<table>%s</table>' % rows


def unload(env):
    env = env(su=True)
    Rec = env['mw.demo.record']
    tracked = {}
    for r in Rec.search([]):
        tracked.setdefault(r.res_model, []).append(r.res_id)
    partners = env['res.partner'].with_context(active_test=False).browse(tracked.get('res.partner', [])).exists()
    pids = partners.ids
    pclause = [('partner_id', 'in', pids)] if pids else [('id', '=', 0)]

    def browse(model, extra_domain=None):
        recs = env[model].with_context(active_test=False).browse(tracked.get(model, [])).exists()
        if extra_domain:
            recs |= env[model].with_context(active_test=False).search(extra_domain)
        return recs

    # service side
    tickets = browse('mw.ticket', pclause)
    amcs = browse('mw.amc', pclause)
    assets = browse('mw.asset', pclause)
    env['crm.lead'].with_context(active_test=False).search(['|', ('mw_asset_id', 'in', assets.ids), ('mw_amc_id', 'in', amcs.ids)]).write(
        {'mw_asset_id': False, 'mw_amc_id': False})
    tickets.unlink()
    amcs.unlink()
    assets.unlink()

    projects = browse('mw.project', pclause)
    pos = browse('purchase.order', pclause) | env['purchase.order'].search([('mw_project_id', 'in', projects.ids)])
    sos = browse('sale.order', pclause)

    # stock: remove receipts of demo POs and any delivery of demo orders
    pickings = pos.mapped('picking_ids') | sos.mapped('picking_ids')
    if pickings:
        moves = pickings.mapped('move_ids')
        for ml in moves.mapped('move_line_ids').filtered(lambda l: l.state == 'done' and l.product_id.is_storable):
            env['stock.quant']._update_available_quantity(ml.product_id, ml.location_dest_id, -ml.quantity, lot_id=ml.lot_id)
            env['stock.quant']._update_available_quantity(ml.product_id, ml.location_id, ml.quantity, lot_id=ml.lot_id)
        env.flush_all()
        if moves:
            env.cr.execute('DELETE FROM stock_move_line WHERE move_id IN %s', [tuple(moves.ids)])
            env.cr.execute('DELETE FROM stock_move WHERE id IN %s', [tuple(moves.ids)])
        env.cr.execute('DELETE FROM stock_picking WHERE id IN %s', [tuple(pickings.ids)])
        env.invalidate_all()
        env['stock.quant'].search([('quantity', '=', 0), ('reserved_quantity', '=', 0)]).unlink()

    # money
    pays = browse('account.payment', pclause) | env['account.payment'].search([('mw_project_id', 'in', projects.ids)])
    for pay in pays:
        if pay.state != 'draft':
            pay.action_draft()
    pays.with_context(force_delete=True).unlink()
    moves = browse('account.move', pclause) | env['account.move'].search([('mw_ra_bill_id', '!=', False)])
    moves = moves.exists()
    moves.filtered(lambda m: m.state == 'posted').button_draft()
    moves.with_context(force_delete=True).unlink()

    # purchase
    for po in pos.exists():
        if po.state != 'cancel':
            po.write({'state': 'cancel'})
    pos.exists().unlink()

    # projects and their Odoo projects
    odoo_projects = projects.mapped('project_id') | browse('project.project')
    env['mail.activity'].search([('res_model', '=', 'mw.project'), ('res_id', 'in', projects.ids)]).unlink()
    projects.unlink()
    odoo_projects = odoo_projects.exists()
    if 'project.collaborator' in env:
        env['project.collaborator'].search([('project_id', 'in', odoo_projects.ids)]).unlink()
    for pr in odoo_projects:
        pr.with_context(active_test=False).task_ids.unlink()
        pr.unlink()

    # sales
    for so in sos.exists():
        so.mw_project_ids.unlink()
        if so.state != 'cancel':
            so._action_cancel()
    sos.exists().unlink()
    browse('crm.lead', pclause).unlink()
    browse('product.supplierinfo', [('partner_id', 'in', pids)] if pids else None).unlink()

    # leftover wizard rows still point at demo partners
    env['account.payment.register'].search([('partner_id', 'in', pids)]).unlink()
    env['mw.receipt.wizard'].search([]).unlink()

    # partners: contacts first, then companies
    for p in partners.sorted(lambda x: 0 if x.parent_id else 1):
        if not p.exists():
            continue
        try:
            with env.cr.savepoint():
                p.child_ids.unlink()
                p.unlink()
        except Exception:  # noqa: BLE001
            p.active = False
    Rec.search([]).unlink()
    env['ir.config_parameter'].sudo().set_str('ochre_menatwork.demo_waiting', '[]')
    # partner-rank updates queued for partners deleted above would fail at commit
    env.cr.postcommit.clear()
    _logger.info('ochre_menatwork: demo data removed')
    return True
