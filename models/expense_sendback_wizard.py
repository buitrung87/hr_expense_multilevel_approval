# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ExpenseSendbackWizard(models.TransientModel):
    _name = 'expense.sendback.wizard'
    _description = 'Expense Send Back Wizard'

    sheet_id = fields.Many2one('hr.expense.sheet', required=True)
    note = fields.Text(
        string='Request Changes', 
        required=True,
        placeholder="Please specify what changes are needed..."
    )

    def action_sendback_confirm(self):
        self.ensure_one()
        
        # Validate
        if not self.note or not self.note.strip():
            raise UserError(_('Please specify what changes are needed.'))
        
        if not self.sheet_id.can_approve:
            raise UserError(_('You do not have permission to send back this expense report.'))
        
        if self.sheet_id.state != 'submit':
            raise UserError(_('This expense report is not in a state that can be sent back.'))
        
        # Use Odoo's built-in reset method
        self.sheet_id._do_reset_approval()
        
        # Reset approval workflow
        self.sheet_id.sudo().write({
            'approval_step': 0,
            'approver_ids': [(5, 0, 0)],
        })
        
        # Log action in our custom history
        self.sheet_id._log_approval_action(
            'send_back',
            self.note,
            self.env.user
        )
        
        # Notify employee
        self.sheet_id.message_post(
            body=_('↺ <strong>Sent back by %s for corrections</strong><br/><br/>Requested changes:<br/>%s') % (
                self.env.user.name,
                self.note
            ),
            subject=_('Expense Report - Changes Requested'),
            subtype_xmlid='mail.mt_comment'
        )
        
        # Create activity for employee
        if self.sheet_id.employee_id.user_id:
            self.sheet_id.activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=self.sheet_id.employee_id.user_id.id,
                summary=_('Expense Report - Changes Requested'),
                note=self.note
            )
        
        # Return action to close wizard and refresh view
        return {
            'type': 'ir.actions.act_window_close',
        }