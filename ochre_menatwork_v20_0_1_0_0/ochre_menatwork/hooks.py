import logging

_logger = logging.getLogger(__name__)

PASSWORD = '1234'

DEPARTMENTS = ['Management', 'Sales and Estimation', 'Design', 'Projects', 'Purchase and Stores',
               'Billing and Accounts', 'Service and AMC', 'HR and Admin']

# login, name, job, department, groups (module xmlids), manager login
USERS = [
    ('ravi', 'Ravi Kumawat', 'Founder and Director', 'Management', ['group_director'], None),
    ('ganpat', 'Ganpat Choudhary', 'Founder and Director', 'Management', ['group_director'], None),
    ('mahesh', 'Mahesh Sharma', 'Head, Sales and Estimation', 'Sales and Estimation', ['group_sales_head'], 'ravi'),
    ('ankit', 'Ankit Jain', 'Sales and Estimation Engineer', 'Sales and Estimation', ['group_sales_user'], 'mahesh'),
    ('pooja', 'Pooja Agarwal', 'Estimation Engineer', 'Sales and Estimation', ['group_sales_user'], 'mahesh'),
    ('vikas', 'Vikas Saini', 'Head, Design and Drawings', 'Design', ['group_design_head'], 'ravi'),
    ('neha', 'Neha Mathur', 'MEP Draughtsman', 'Design', ['group_design_user'], 'vikas'),
    ('suresh', 'Suresh Choudhary', 'Head, Projects', 'Projects', ['group_projects_head'], 'ganpat'),
    ('rohit', 'Rohit Meena', 'Site Engineer, Electrical', 'Projects', ['group_projects_user'], 'suresh'),
    ('deepak', 'Deepak Yadav', 'Site Engineer, HVAC and Fire', 'Projects', ['group_projects_user'], 'suresh'),
    ('arjun', 'Arjun Rathore', 'Site Engineer, Plumbing and LV', 'Projects', ['group_projects_user'], 'suresh'),
    ('manoj', 'Manoj Khandelwal', 'Head, Purchase and Stores', 'Purchase and Stores', ['group_purchase_head'], 'ganpat'),
    ('kapil', 'Kapil Soni', 'Purchase Executive', 'Purchase and Stores', ['group_purchase_user'], 'manoj'),
    ('rajesh', 'Rajesh Gupta', 'Head, Billing and Accounts', 'Billing and Accounts', ['group_accounts_head'], 'ravi'),
    ('priya', 'Priya Sharma', 'Billing Engineer (QS)', 'Billing and Accounts', ['group_accounts_user'], 'rajesh'),
    ('sunita', 'Sunita Jangid', 'Accounts Executive', 'Billing and Accounts', ['group_accounts_user'], 'rajesh'),
    ('naveen', 'Naveen Bhati', 'Head, Service and AMC', 'Service and AMC', ['group_service_head'], 'ganpat'),
    ('sandeep', 'Sandeep Gurjar', 'Service Engineer', 'Service and AMC', ['group_service_user'], 'naveen'),
    ('kavita', 'Kavita Rathi', 'HR and Admin Executive', 'HR and Admin', [], 'ganpat'),
    ('lokesh', 'Lokesh Tak', 'IT and Systems (view only)', 'HR and Admin', ['group_support'], 'ganpat'),
]

# employees without a login: field crew
CREW = [
    ('Ramesh Bairwa', 'Electrician (licensed wireman)', 'Projects', 'rohit'),
    ('Shankar Lal Prajapat', 'HVAC Technician', 'Projects', 'deepak'),
    ('Mohan Singh Shekhawat', 'Fire Systems Technician', 'Projects', 'deepak'),
    ('Bhanwar Lal Kumhar', 'Plumber', 'Projects', 'arjun'),
    ('Imran Khan', 'LV and CCTV Technician', 'Projects', 'arjun'),
    ('Gopal Regar', 'Service Technician', 'Service and AMC', 'sandeep'),
    ('Hemant Swami', 'Service Technician, HVAC', 'Service and AMC', 'sandeep'),
]


def gstin(state_code, pan10):
    """GSTIN with a valid check character."""
    chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    body = '%s%s1Z' % (state_code, pan10)
    total = 0
    for i, ch in enumerate(body):
        v = chars.index(ch) * (1 if i % 2 == 0 else 2)
        total += v // 36 + v % 36
    return body + chars[(36 - total % 36) % 36]


def _setup_company(env):
    company = env.company
    india = env.ref('base.in')
    vals = {
        'name': 'Men At Work Engineers (I) Pvt. Ltd.',
        'street': 'Demo address line 1', 'street2': 'Mansarovar', 'city': 'Jaipur', 'zip': '302000',
        'state_id': env.ref('base.state_in_rj').id, 'country_id': india.id,
        'email': 'info@example.com', 'phone': '+91 00000 00001', 'website': False,
        'vat': gstin('08', 'AAAAA0000A'),
        'po_double_validation': 'two_step', 'po_double_validation_amount': 500000.0,
    }
    company.sudo().write(vals)
    company.partner_id.sudo().write({'email': 'info@example.com', 'phone': '+91 00000 00001'})


def _set_language(env):
    """English (India): dd/mm/yyyy dates and lakh-style grouping on every user."""
    Lang = env['res.lang'].with_context(active_test=False)
    lang = Lang.search([('code', '=', 'en_IN')], limit=1)
    if not lang:
        return 'en_US'
    if not lang.active:
        Lang._activate_lang('en_IN')
    return 'en_IN'


def _rename_admin(env):
    admin = env.ref('base.user_admin')
    admin.sudo().write({'login': 'ochre', 'name': 'Ochre Admin', 'password': PASSWORD,
                        'email': 'ochre@example.com', 'notification_type': 'inbox'})


def _setup_users(env):
    """Create or refresh users, departments and employees. Returns {login: res.users}."""
    Users = env['res.users'].sudo().with_context(no_reset_password=True, mail_create_nosubscribe=True)
    Dept = env['hr.department'].sudo()
    Emp = env['hr.employee'].sudo()
    depts = {}
    for d in DEPARTMENTS:
        depts[d] = Dept.search([('name', '=', d)], limit=1) or Dept.create({'name': d})
    base_user = env.ref('base.group_user')
    users = {}
    for login, name, job, dept, groups, _mgr in USERS:
        gids = [base_user.id] + [env.ref('ochre_menatwork.' + g).id for g in groups]
        u = Users.with_context(active_test=False).search([('login', '=', login)], limit=1)
        vals = {'name': name, 'login': login, 'email': '%s@example.com' % login,
                'notification_type': 'inbox', 'active': True, 'group_ids': [(6, 0, gids)]}
        if u:
            u.write(vals)
        else:
            vals['password'] = PASSWORD
            u = Users.create(vals)
        users[login] = u
    users['ochre'] = env.ref('base.user_admin')
    emps = {}
    for login, name, job, dept, _g, mgr in USERS:
        u = users[login]
        e = Emp.search([('user_id', '=', u.id)], limit=1)
        vals = {'name': name, 'job_title': job, 'department_id': depts[dept].id, 'user_id': u.id,
                'work_email': '%s@example.com' % login, 'work_phone': '+91 00000 1%04d' % (u.id % 10000)}
        e = e.write(vals) and e if e else Emp.create(vals)
        emps[login] = e
    for login, name, job, dept, _g, mgr in USERS:
        if mgr:
            emps[login].parent_id = emps[mgr].id
    for i, (name, job, dept, mgr) in enumerate(CREW):
        e = Emp.search([('name', '=', name)], limit=1)
        vals = {'name': name, 'job_title': job, 'department_id': depts[dept].id,
                'parent_id': emps[mgr].id, 'work_phone': '+91 00000 2%04d' % i}
        if e:
            e.write(vals)
        else:
            Emp.create(vals)
    for dept, head in [('Management', 'ravi'), ('Sales and Estimation', 'mahesh'), ('Design', 'vikas'),
                       ('Projects', 'suresh'), ('Purchase and Stores', 'manoj'), ('Billing and Accounts', 'rajesh'),
                       ('Service and AMC', 'naveen'), ('HR and Admin', 'ganpat')]:
        depts[dept].manager_id = emps[head].id
    # sales team
    team = env.ref('sales_team.team_sales_department', raise_if_not_found=False)
    if team:
        team.sudo().write({'name': 'MEP Sales', 'user_id': users['mahesh'].id,
                           'member_ids': [(6, 0, [users['mahesh'].id, users['ankit'].id, users['pooja'].id])]})
    return users


def _activate_gst(env):
    ct = env['account.chart.template'].with_company(env.company)
    for x in ('sgst_sale_18', 'igst_sale_18', 'sgst_purchase_18', 'igst_purchase_18'):
        t = ct.ref(x, raise_if_not_found=False)
        if t:
            (t | t.children_tax_ids).sudo().write({'active': True})


def post_init_hook(env):
    _setup_company(env)
    lang = _set_language(env)
    _rename_admin(env)
    users = _setup_users(env)
    users_all = env['res.users'].sudo().search([('share', '=', False), ('login', '!=', '__system__')])
    users_all.write({'lang': lang})
    env.company.partner_id.sudo().lang = lang
    # security notices about the admin rename would sit in the queue: nothing leaves this database
    env['mail.mail'].sudo().search([('state', '=', 'outgoing')]).unlink()
    try:
        _activate_gst(env)
    except Exception:  # noqa: BLE001
        _logger.exception('GST activation skipped')
    try:
        with env.cr.savepoint():
            from . import demo_loader
            demo_loader.load(env, users)
            _logger.info('ochre_menatwork: demo data loaded (%s records)', env['mw.demo.record'].search_count([]))
    except Exception:  # noqa: BLE001
        env.invalidate_all()
        env.cr.postcommit.clear()  # callbacks registered by rolled-back demo records
        _logger.exception('ochre_menatwork: demo data could not be loaded; load it from Configuration > Demo Data')
    env['mail.mail'].sudo().search([('state', '=', 'outgoing')]).unlink()
