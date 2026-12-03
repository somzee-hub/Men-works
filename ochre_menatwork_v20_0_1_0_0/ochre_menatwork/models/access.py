from odoo import api, fields, models
from odoo.exceptions import UserError
from .common import is_director

ROLES = [
    ('sales_user', 'Sales Executive', 'group_sales_user',
     'Own enquiries and quotations. Builds BOQ from area. Cannot confirm a quotation below the margin floor.'),
    ('sales_head', 'Sales Head', 'group_sales_head', 'All enquiries and quotations of the team. Requests margin approvals.'),
    ('design_user', 'Draughtsman / Design Engineer', 'group_design_user',
     'Drawings and material submittals on every project. Submits to the consultant and records comments.'),
    ('design_head', 'Design Head', 'group_design_head', 'Everything in Design, plus records consultant approvals.'),
    ('projects_user', 'Site Engineer (own projects)', 'group_projects_user',
     'Only projects where this person is the site engineer: site log, hindrances, checklists, tests, expenses, timesheets.'),
    ('projects_head', 'Projects Head', 'group_projects_head',
     'Every project. Moves projects through the gates, approves site expenses, sees project money.'),
    ('purchase_user', 'Purchase Executive', 'group_purchase_user', 'Raises RFQs from project materials, receives goods.'),
    ('purchase_head', 'Purchase Head', 'group_purchase_head', 'Approves POs above the Purchase Head limit.'),
    ('accounts_user', 'Billing / Accounts Executive', 'group_accounts_user',
     'Prepares RA bills, submits to client, records certification, raises invoices, records receipts.'),
    ('accounts_head', 'Accounts Head', 'group_accounts_head', 'Checks RA bills prepared by others. Closes projects after DLP.'),
    ('service_user', 'Service Engineer', 'group_service_user', 'Service tickets, AMC visits, spares quotations.'),
    ('service_head', 'Service Head', 'group_service_head', 'Assigns and closes tickets, starts AMCs.'),
    ('support', 'Support, view only', 'group_support',
     'Reads every MEP record. Cannot create, change or delete anything. For IT, auditors and Ochre support.'),
]
ROLE_GROUP = {r[0]: r[2] for r in ROLES}
ROLE_NOTE = {r[0]: r[3] for r in ROLES}


class MwAccessWizard(models.TransientModel):
    _name = 'mw.access.wizard'
    _description = 'Give Access'

    mode = fields.Selection([('existing', 'Existing user'), ('new', 'New user')], default='existing', required=True)
    user_id = fields.Many2one('res.users', 'User', domain=[('share', '=', False)])
    name = fields.Char()
    login = fields.Char('Login')
    password = fields.Char('First password')
    role = fields.Selection([(r[0], r[1]) for r in ROLES], required=True, default='projects_user')
    allowed = fields.Boolean('Access allowed', default=True)
    current_role = fields.Char(compute='_compute_preview')
    preview = fields.Text(compute='_compute_preview')

    @api.depends('role', 'user_id', 'allowed')
    def _compute_preview(self):
        for w in self:
            cur = []
            if w.user_id:
                for key, label, xml, _n in ROLES:
                    if self.env.ref('ochre_menatwork.' + xml) in w.user_id.sudo().group_ids:
                        cur.append(label)
            w.current_role = ', '.join(cur) or 'No MEP role'
            w.preview = ('Access blocked. The user cannot log in.' if not w.allowed
                         else ROLE_NOTE.get(w.role, ''))

    def action_apply(self):
        self.ensure_one()
        if not is_director(self.env):
            raise UserError('Only a Director can give or change access.')
        Users = self.env['res.users'].sudo()
        director = self.env.ref('ochre_menatwork.group_director')
        if self.mode == 'new':
            if not (self.name and self.login and self.password):
                raise UserError('Enter name, login and first password.')
            if Users.with_context(active_test=False).search_count([('login', '=', self.login)]):
                raise UserError('Login %s is already taken.' % self.login)
            user = Users.create({'name': self.name, 'login': self.login, 'password': self.password,
                                 'email': '%s@example.com' % self.login, 'notification_type': 'inbox',
                                 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        else:
            user = self.user_id.sudo()
            if not user:
                raise UserError('Choose the user.')
        if user.login in ('ochre', '__system__') or director in user.all_group_ids or user.has_group('base.group_system'):
            raise UserError('Directors and the Ochre admin are not changed from this screen.')
        mw_groups = self.env['res.groups'].browse([self.env.ref('ochre_menatwork.' + r[2]).id for r in ROLES])
        keep = user.group_ids - mw_groups
        user.write({'group_ids': [(6, 0, (keep | self.env.ref('ochre_menatwork.' + ROLE_GROUP[self.role])).ids)],
                    'active': self.allowed})
        emp = self.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
        if not emp and self.mode == 'new':
            self.env['hr.employee'].sudo().create({'name': user.name, 'user_id': user.id, 'work_email': user.email})
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': '%s: %s' % (user.name, 'access blocked' if not self.allowed else dict(
                    self._fields['role'].selection)[self.role]), 'type': 'success', 'sticky': False,
                    'next': {'type': 'ir.actions.act_window_close'}}}


class ResUsers(models.Model):
    _inherit = 'res.users'

    mw_role = fields.Char('MEP role', compute='_compute_mw_role')

    def _compute_mw_role(self):
        refs = [(r[1], self.env.ref('ochre_menatwork.' + r[2], raise_if_not_found=False)) for r in ROLES]
        director = self.env.ref('ochre_menatwork.group_director', raise_if_not_found=False)
        for u in self:
            groups = u.sudo().group_ids
            if director and director in groups:
                u.mw_role = 'Director'
                continue
            u.mw_role = ', '.join(label for label, g in refs if g and g in groups) or ''

    def action_mw_change_access(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mw.access.wizard', 'view_mode': 'form', 'target': 'new',
                'name': 'Give Access', 'context': {'default_user_id': self.id, 'default_mode': 'existing'}}
