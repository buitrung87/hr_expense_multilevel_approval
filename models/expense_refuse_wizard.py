# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ExpenseRefuseWizard(models.TransientModel):
    _name = 'expense.refuse.wizard'
    _description = 'Expense Refuse Wizard'

    sheet_id = fields.Many2one('hr.expense.sheet', required=True)
    reason = fields.Text(string='Refusal Reason', required=True)

    def action_refuse_confirm(self):
        self.ensure_one()
        
        # Validate
        if not self.reason or not self.reason.strip():
            raise UserError(_('Please provide a reason for refusing this expense report.'))
        
        if not self.sheet_id.can_approve:
            raise UserError(_('You do not have permission to refuse this expense report.'))
        
        if self.sheet_id.state != 'submit':
            raise UserError(_('This expense report is not in a state that can be refused.'))
        
        # Use Odoo's built-in refuse method
        self.sheet_id._do_refuse(self.reason)
        
        # Reset approval workflow
        self.sheet_id.sudo().write({
            'approval_step': 0,
            'approver_ids': [(5, 0, 0)],
        })
        
        # Log action in our custom history
        self.sheet_id._log_approval_action(
            'refuse',
            self.reason,
            self.env.user
        )
        
        # Return action to close wizard and refresh view
        return {
            'type': 'ir.actions.act_window_close',
        }