# -*- coding: utf-8 -*-
from odoo import models, fields, api


class ExpenseApprovalHistory(models.Model):
    _name = 'expense.approval.history'
    _description = 'Expense Approval History'
    _order = 'create_date desc'

    sheet_id = fields.Many2one(
        'hr.expense.sheet',
        string='Expense Report',
        required=True,
        ondelete='cascade'
    )
    
    user_id = fields.Many2one(
        'res.users',
        string='User',
        required=True
    )
    
    action = fields.Selection([
        ('submit', 'Submitted'),
        ('approve', 'Approved'),
        ('refuse', 'Refused'),
        ('send_back', 'Sent Back'),
        ('finalize', 'Finalized'),
    ], string='Action', required=True)
    
    note = fields.Text(string='Note')
    
    approval_step = fields.Integer(string='Approval Step')
    
    create_date = fields.Datetime(string='Date', readonly=True)