# -*- coding: utf-8 -*-
from odoo import models, fields, api


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    general_director_id = fields.Many2one(
        'res.users',
        string='General Director',
        config_parameter='hr_expense_multilevel_approval.general_director_id'
    )
    
    # Rename to avoid reserved "default_" prefix which requires default_model
    fallback_approver_id = fields.Many2one(
        'res.users',
        string='Default Approver (Fallback)',
        config_parameter='hr_expense_multilevel_approval.default_approver_id',
        help="Used when approver is missing in hierarchy"
    )
    
    is_branch = fields.Boolean(
        string='Is Branch',
        related='company_id.is_branch',
        readonly=False,
        help='Mark this company as a branch (chi nhánh). If unchecked, it is the head office.'
    )
    
    # Explicit accounting approvers at company level
    accounting_approver_ids = fields.Many2many(
        'res.users',
        string='Accounting Approvers',
        related='company_id.expense_accounting_approver_ids',
        readonly=False,
        help='Users who will be assigned at the Accounting step.'
    )
    
    escalation_hours = fields.Integer(
        string='Escalation Hours',
        default=48,
        config_parameter='hr_expense_multilevel_approval.escalation_hours',
        help="Hours before approval is escalated"
    )
    
    auto_create_vendor_bill = fields.Boolean(
        string='Auto Create Vendor Bill',
        config_parameter='hr_expense_multilevel_approval.auto_create_vendor_bill',
        help="Automatically create vendor bill after final approval"
    )