from odoo.exceptions import UserError

P = 'ochre_menatwork.'

DEFAULTS = {
    'margin_floor': 15.0,          # % gross margin below which a quotation needs Director approval
    'advance_pct': 10.0,           # mobilisation advance % of contract value
    'retention_pct': 5.0,          # retention held by client on every RA bill
    'tds_pct': 2.0,                # TDS u/s 194C deducted by client on every RA bill
    'qty_tolerance_pct': 5.0,      # cumulative billed qty may exceed BOQ qty by this % before a variation approval
    'exec_pct_for_testing': 95.0,  # % of contract value executed before testing can start
    'po_director_limit': 2500000.0,  # PO total above which only the Director approves
    'po_head_limit': 500000.0,     # PO total above which Purchase Head approval is needed (Odoo double validation)
    'expense_director_limit': 25000.0,  # site expense above which only the Director approves
    'drawing_sla_days': 14.0,      # days a drawing may sit with the consultant before it shows as late
    'earth_max_ohm': 1.0,          # IS 3043 practice: earth resistance at each pit, ohm
    'ir_min_mohm': 1.0,            # insulation resistance minimum, megaohm (LT cables at 500 V / 1 kV)
    'hydro_factor': 1.5,           # hydro test at 1.5 x working pressure, held 2 hours
    'sla_critical_h': 4.0,
    'sla_high_h': 24.0,
    'sla_normal_h': 72.0,
    'amc_renewal_days': 60.0,      # open a renewal opportunity this many days before AMC end
    'service_due_days': 15.0,      # open a preventive ticket this many days before a service due date
    'labour_share_pct': 20.0,      # share of budgeted cost that is installation labour (subcontract POs)
}


def param(env, key, default=None):
    if default is None:
        default = DEFAULTS.get(key, 0.0)
    return env['ir.config_parameter'].sudo().get_float(P + key, default)


def require(env, xmlids, message):
    """Raise unless the user holds one of the groups (superuser passes)."""
    if env.su:
        return True
    user = env.user
    if isinstance(xmlids, str):
        xmlids = [xmlids]
    if any(user.has_group(x if '.' in x else 'ochre_menatwork.' + x) for x in xmlids):
        return True
    raise UserError(message)


def is_director(env):
    return env.su or env.user.has_group('ochre_menatwork.group_director')


def inr(amount):
    """Indian style rupee figure in lakh / crore."""
    amount = amount or 0.0
    a = abs(amount)
    sign = '-' if amount < 0 else ''
    if a >= 1e7:
        return '%s₹%.2f Cr' % (sign, a / 1e7)
    if a >= 1e5:
        return '%s₹%.2f L' % (sign, a / 1e5)
    return '%s₹%s' % (sign, '{:,.0f}'.format(a))
