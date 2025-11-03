# -*- coding: utf-8 -*-
from odoo import models, fields


class ResCompany(models.Model):
    _inherit = 'res.company'

    is_branch = fields.Boolean(
        string='Is Branch',
        help='Check if this company is a branch (chi nhánh). If unchecked, it is the head office.'
    )

    expense_accounting_approver_ids = fields.Many2many(
        'res.users',
        string='Accounting Approvers',
        help='Users designated to approve at the Accounting step.'
    )