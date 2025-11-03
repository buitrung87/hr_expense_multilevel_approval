from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import timedelta
import logging

_logger = logging.getLogger(__name__)


class HrExpenseSheet(models.Model):
    _inherit = 'hr.expense.sheet'

    # ==================== FIELDS ====================
    
    approval_step = fields.Integer(
        string='Approval Step',
        default=0,
        tracking=True,
        help="0=Draft, 1=Manager, 2=Branch Manager, 3=General Director, 4=Accounting"
    )
    
    approver_ids = fields.Many2many(
        'res.users',
        'expense_sheet_approver_rel',
        'sheet_id',
        'user_id',
        string='Current Approvers',
        help="Users who can approve at current step"
    )
    
    approval_history_ids = fields.One2many(
        'expense.approval.history',
        'sheet_id',
        string='Approval History',
        readonly=True
    )
    
    team_leader_id = fields.Many2one(
        'res.users',
        string='Team Leader',
        compute='_compute_approvers',
        store=True
    )
    
    branch_manager_id = fields.Many2one(
        'res.users',
        string='Branch Manager',
        compute='_compute_approvers',
        store=True
    )
    
    general_director_id = fields.Many2one(
        'res.users',
        string='General Director',
        compute='_compute_approvers',
        store=True
    )
    
    accounting_approver_ids = fields.Many2many(
        'res.users',
        'expense_sheet_accounting_rel',
        string='Accounting Approvers',
        compute='_compute_accounting_approvers',
        store=True
    )
    
    requester_level = fields.Selection([
        ('staff', 'Staff'),
        ('manager', 'Manager'),
        ('branch_manager', 'Branch Manager'),
        ('general_director', 'General Director'),
    ], string='Requester Level', compute='_compute_requester_level', store=True)
    
    can_approve = fields.Boolean(
        compute='_compute_can_approve',
        string='Can Approve'
    )
    
    workflow_info = fields.Html(
        compute='_compute_workflow_info',
        string='Workflow Progress'
    )
    
    last_action_date = fields.Datetime(
        string='Last Action Date',
        help="Last approval action date, used for escalation"
    )
    
    is_escalated = fields.Boolean(
        string='Escalated',
        default=False,
        help="Whether this report has been escalated due to delay"
    )
    
    # ==================== COMPUTE METHODS ====================
    
    def _is_branch_manager(self, employee):
        """Check if an employee is a branch manager"""
        if not employee:
            return False
        
        # Check if Branch Manager by job title
        if employee.job_id and 'branch manager' in employee.job_id.name.lower():
            return True
        
        # Check if Manager by having direct reports with second level
        subordinates = self.env['hr.employee'].search([
            ('parent_id', '=', employee.id)
        ])
        
        if subordinates:
            has_second_level = any(
                self.env['hr.employee'].search_count([
                    ('parent_id', '=', sub.id)
                ]) > 0
                for sub in subordinates
            )
            return has_second_level
        
        return False
    
    @api.depends('employee_id', 'employee_id.parent_id', 'employee_id.job_id')
    def _compute_requester_level(self):
        """Determine requester level based on hierarchy and role"""
        for sheet in self:
            if not sheet.employee_id:
                sheet.requester_level = 'staff'
                continue
            
            employee = sheet.employee_id
            
            # Check if General Director
            gd_group = self.env.ref(
                'hr_expense_multilevel_approval.group_general_director',
                raise_if_not_found=False
            )
            if gd_group and employee.user_id in gd_group.users:
                sheet.requester_level = 'general_director'
                continue
            
            if employee.job_id and any(keyword in employee.job_id.name.lower() for keyword in [
                'general director', 'giám đốc điều hành', 'tổng giám đốc'
            ]):
                sheet.requester_level = 'general_director'
                continue
            
            # Check if Branch Manager
            if employee.job_id and 'branch manager' in employee.job_id.name.lower():
                sheet.requester_level = 'branch_manager'
                continue
            
            # Check if Manager by having direct reports
            subordinates = self.env['hr.employee'].search([
                ('parent_id', '=', employee.id)
            ])
            
            if not subordinates:
                sheet.requester_level = 'staff'
            else:
                has_second_level = any(
                    self.env['hr.employee'].search_count([
                        ('parent_id', '=', sub.id)
                    ]) > 0
                    for sub in subordinates
                )
                
                sheet.requester_level = 'branch_manager' if has_second_level else 'manager'
    
    @api.depends('employee_id', 'employee_id.parent_id', 'requester_level', 'company_id')
    def _compute_approvers(self):
        """Compute all approvers in the chain"""
        for sheet in self:
            employee = sheet.employee_id
            
            if not employee:
                sheet.team_leader_id = False
                sheet.branch_manager_id = False
                sheet.general_director_id = False
                continue
            
            is_branch = bool(sheet.company_id and sheet.company_id.is_branch)
            # Check if employee reports directly to branch manager
            parent_is_branch_manager = employee.parent_id and sheet._is_branch_manager(employee.parent_id)
            # Team Leader/Manager (direct parent)
            if sheet.requester_level == 'staff':
                if parent_is_branch_manager:
                    # Special case: Staff reports directly to Branch Manager
                    # No team leader, BM is the first approver
                    sheet.team_leader_id = False
                elif employee.parent_id:
                    # Normal case: Staff has a regular manager
                    sheet.team_leader_id = employee.parent_id.user_id
                else:
                    sheet.team_leader_id = False
            else:
                sheet.team_leader_id = False
            
            # Branch Manager
            if is_branch:
                if sheet.requester_level == 'staff':
                    if parent_is_branch_manager:
                        # ========== CRITICAL FIX ==========
                        # Staff reports directly to BM
                        # Set parent (who IS the BM) as branch_manager_id
                        sheet.branch_manager_id = employee.parent_id.user_id
                        _logger.info(f"Sheet {sheet.id}: Staff reports directly to BM {employee.parent_id.name}")
                    elif employee.parent_id and employee.parent_id.parent_id:
                        # Standard 3-level: Staff -> Manager -> BM
                        sheet.branch_manager_id = employee.parent_id.parent_id.user_id
                    else:
                         sheet.branch_manager_id = False
                elif sheet.requester_level == 'manager' and employee.parent_id:
                    # Manager's parent is BM
                    sheet.branch_manager_id = employee.parent_id.user_id
                else:
                    sheet.branch_manager_id = False
            else:
            # Head Office: No branch manager
                sheet.branch_manager_id = False
        
            # General Director - always needed
            sheet.general_director_id = sheet._find_general_director()
    
    @api.depends('company_id', 'state', 'approval_step')
    def _compute_accounting_approvers(self):
        """Get accounting approvers"""
        for sheet in self:
            approvers = sheet.company_id.expense_accounting_approver_ids if sheet.company_id else False
            
            if not approvers:
                group = self.env.ref(
                    'hr_expense_multilevel_approval.group_accounting_approver',
                    raise_if_not_found=False
                )
                if not group:
                    group = self.env.ref('account.group_account_manager', raise_if_not_found=False)
                
                if group:
                    approvers = group.users
            
            active_users = approvers.filtered(lambda u: u.active) if approvers else self.env['res.users']
            sheet.accounting_approver_ids = active_users
    
    @api.depends('approval_step', 'approver_ids', 'state')
    def _compute_can_approve(self):
        """Check if current user can approve"""
        current_user = self.env.user
        
        for sheet in self:
            sheet.can_approve = (
                sheet.state == 'submit' and
                sheet.approval_step > 0 and
                current_user in sheet.approver_ids
            )
    
    @api.depends('approval_step', 'requester_level', 'approval_history_ids', 'company_id')
    def _compute_workflow_info(self):
        """Generate HTML workflow visualization"""
        for sheet in self:
            if sheet.approval_step == 0:
                sheet.workflow_info = '<p>Not submitted yet</p>'
                continue
            
            current_step = sheet.approval_step
            is_branch = bool(sheet.company_id and sheet.company_id.is_branch)
            
            workflow = []
            
            if is_branch:
                # BRANCH WORKFLOWS
                if sheet.requester_level == 'staff':
                    workflow = [
                        ('Manager', 1, sheet.team_leader_id),
                        ('Branch Manager', 2, sheet.branch_manager_id),
                        ('General Director', 3, sheet.general_director_id),
                        ('Accounting', 4, sheet.accounting_approver_ids),
                    ]
                elif sheet.requester_level == 'manager':
                    workflow = [
                        ('Branch Manager', 2, sheet.branch_manager_id),
                        ('General Director', 3, sheet.general_director_id),
                        ('Accounting', 4, sheet.accounting_approver_ids),
                    ]
                else:  # branch_manager
                    workflow = [
                        ('General Director', 3, sheet.general_director_id),
                        ('Accounting', 4, sheet.accounting_approver_ids),
                    ]
            else:
                # HEAD OFFICE WORKFLOWS
                if sheet.requester_level == 'general_director':
                    workflow = [
                        ('General Director (Auto)', 3, sheet.general_director_id),
                        ('Accounting', 4, sheet.accounting_approver_ids),
                    ]
                elif sheet.requester_level == 'manager':
                    workflow = [
                        ('General Director', 3, sheet.general_director_id),
                        ('Accounting', 4, sheet.accounting_approver_ids),
                    ]
                else:  # staff
                    workflow = [
                        ('Manager', 1, sheet.team_leader_id),
                        ('General Director', 3, sheet.general_director_id),
                        ('Accounting', 4, sheet.accounting_approver_ids),
                    ]
            
            html = '<div style="margin: 10px 0;">'
            html += f'<p><strong>Location:</strong> {"🏢 Branch" if is_branch else "🏛️ Head Office"}</p>'
            
            for step_name, step_num, approver in workflow:
                history = sheet.approval_history_ids.filtered(
                    lambda h: h.approval_step == step_num and h.action == 'approve'
                )
                
                if step_num < current_step or (step_num == current_step and history):
                    icon, color = '✓', 'green'
                    status = f"Approved by {history[0].user_id.name}" if history else "Approved"
                elif step_num == current_step:
                    icon, color = '●', 'orange'
                    approver_names = ', '.join(approver.mapped('name')) if approver else 'Not assigned'
                    status = f"Waiting: {approver_names}"
                else:
                    icon, color = '○', 'gray'
                    status = 'Pending'
                
                html += f'<p style="color: {color}; margin: 5px 0;">'
                html += f'<strong>{icon} {step_name}</strong>: {status}</p>'
            
            html += '</div>'
            sheet.workflow_info = html
    
    def _find_general_director(self):
        """Find General Director user"""
        config_param = self.env['ir.config_parameter'].sudo()
        gd_user_id = config_param.get_param('hr_expense_multilevel_approval.general_director_id')
        
        if gd_user_id:
            gd_user = self.env['res.users'].browse(int(gd_user_id))
            if gd_user.exists():
                return gd_user
        
        gd_group = self.env.ref('hr_expense_multilevel_approval.group_general_director', raise_if_not_found=False)
        if gd_group and gd_group.users:
            return gd_group.users[0]
        
        top_employee = self.env['hr.employee'].search([
            ('parent_id', '=', False),
            ('user_id', '!=', False)
        ], limit=1)
        
        if top_employee:
            return top_employee.user_id
        
        return self.env.ref('base.user_admin')
    
    def _get_default_approver(self):
        """Get default approver"""
        config_param = self.env['ir.config_parameter'].sudo()
        default_approver_id = config_param.get_param('hr_expense_multilevel_approval.default_approver_id')
        
        if default_approver_id:
            return self.env['res.users'].browse(int(default_approver_id))
        
        return self.env.ref('base.user_admin')
    
    # ==================== WORKFLOW INITIALIZATION ====================
    
    def action_submit_sheet(self):
        """Override submit"""
        result = super(HrExpenseSheet, self).action_submit_sheet()
        
        for sheet in self:
            if not sheet.employee_id:
                raise UserError(_('Employee must be set before submission.'))
            
            try:
                sheet._initialize_approval_workflow()
            except Exception as e:
                _logger.error(f"Error initializing workflow: {str(e)}")
                raise UserError(_('Error initializing approval workflow: %s') % str(e))
        
        return result
    
    def _initialize_approval_workflow(self):
        """Initialize approval workflow - FIXED LOGIC"""
        self.ensure_one()
        
        is_branch = bool(self.company_id and self.company_id.is_branch)
        is_gd = (self.requester_level == 'general_director')
        
        _logger.info(
            f"Init workflow - Sheet: {self.id}, Level: {self.requester_level}, "
            f"Branch: {is_branch}, Is GD: {is_gd}"
        )
        
        # ============== HEAD OFFICE ==============
        if not is_branch:
            if is_gd:
                # GD → Auto-approve → Accounting
                approvers = list(self.accounting_approver_ids)
                if approvers:
                    self._set_approval_step(4, approvers)
                    self._log_approval_action('approve', 'Auto-approved by GD', self.env.user)
                    self._trigger_accounting_process()
                else:
                    self._finalize_approval()
            
            elif self.requester_level == 'manager':
                # Manager → GD → Accounting
                if self.general_director_id:
                    self._set_approval_step(3, [self.general_director_id])
                else:
                    self._set_approval_step(3, [self._get_default_approver()])
            
            else:  # staff
                # Staff → Manager → GD → Accounting
                if self.team_leader_id:
                    self._set_approval_step(1, [self.team_leader_id])
                elif self.general_director_id:
                    # Skip to GD if no manager
                    self._set_approval_step(3, [self.general_director_id])
                    self._notify_missing_approver('Manager', 'General Director')
                else:
                    self._set_approval_step(1, [self._get_default_approver()])
        
        # ============== BRANCH OFFICE ==============
        else:
            if self.requester_level == 'staff':
                # Staff → Manager → BM → GD → Accounting
                # ========== FIXED: Check if reports directly to BM ==========
                if not self.team_leader_id and self.branch_manager_id:
                    # Staff reports directly to Branch Manager
                    _logger.info(f"Sheet {self.id}: Staff reports directly to Branch Manager")
                    self._set_approval_step(2, [self.branch_manager_id])  # Start at step 2
                elif self.team_leader_id:
                    self._set_approval_step(1, [self.team_leader_id])
                elif self.branch_manager_id:
                    self._set_approval_step(2, [self.branch_manager_id])
                    self._notify_missing_approver('Manager', 'Branch Manager')
                else:
                    self._set_approval_step(1, [self._get_default_approver()])
            
            elif self.requester_level == 'manager':
                # Manager → BM → GD → Accounting
                if self.branch_manager_id:
                    self._set_approval_step(2, [self.branch_manager_id])  # ← FIX: Start at step 2
                elif self.general_director_id:
                    self._set_approval_step(3, [self.general_director_id])
                    self._notify_missing_approver('Branch Manager', 'General Director')
                else:
                    self._set_approval_step(2, [self._get_default_approver()])
            
            else:  # branch_manager
                # BM → GD → Accounting
                if self.general_director_id:
                    self._set_approval_step(3, [self.general_director_id])  # ← FIX: Start at step 3
                else:
                    self._set_approval_step(3, [self._get_default_approver()])
        
        self._log_approval_action('submit', 'Expense report submitted', self.env.user)
    
    # ==================== APPROVAL ACTIONS ====================
    
    def action_approve(self):
        """Approve current step"""
        self.ensure_one()
        
        if not self.can_approve:
            raise UserError(_('You do not have permission to approve this expense report.'))
        
        self._log_approval_action('approve', f'Approved at step {self.approval_step}', self.env.user)
        self._move_to_next_step()
        
        self.message_post(
            body=_('✓ Approved by %s') % self.env.user.name,
            subject=_('Expense Approved'),
            subtype_xmlid='mail.mt_comment'
        )
    
    def _move_to_next_step(self):
        """Move to next step - FIXED LOGIC"""
        self.ensure_one()
        
        current_step = self.approval_step
        is_branch = bool(self.company_id and self.company_id.is_branch)
        
        # Fixed step mapping for both branch and head office
        # 1=Manager, 2=Branch Manager, 3=General Director, 4=Accounting
        
        if is_branch:
            step_mapping = {
                1: (2, [self.branch_manager_id]),     # Manager → BM
                2: (3, [self.general_director_id]),   # BM → GD
                3: (4, self.accounting_approver_ids), # GD → Accounting
                4: (99, None),                        # Accounting → Finalize
            }
        else:
            # Head Office
            step_mapping = {
                1: (3, [self.general_director_id]),   # Manager → GD
                3: (4, self.accounting_approver_ids), # GD → Accounting
                4: (99, None),                        # Accounting → Finalize
            }
        
        if current_step not in step_mapping:
            _logger.error(f"No mapping for step {current_step}")
            self._finalize_approval()
            return
        
        next_step, approver_data = step_mapping[current_step]
        
        # Special case: Finalize
        if next_step == 99:
            self._finalize_approval()
            return
        
        # Normalize approvers
        approvers = []
        if approver_data is None:
            approvers = []
        elif hasattr(approver_data, 'ids'):
            approvers = list(approver_data)
        elif isinstance(approver_data, list):
            approvers = [a for a in approver_data if a and hasattr(a, 'id')]
        elif approver_data:
            approvers = [approver_data]
        
        # Filter valid users
        approvers = [u for u in approvers if u and u.exists()]
        
        if not approvers:
            _logger.warning(f"No approvers for step {next_step}, using fallback")
            approvers = [self._get_default_approver()]
        
        self._set_approval_step(next_step, approvers)
        
        # Trigger accounting process at step 4
        if next_step == 4:
            self._trigger_accounting_process()
    
    # ==================== HELPER METHODS ====================
    
    def _set_approval_step(self, step, approvers):
        """Set approval step and approvers"""
        self.ensure_one()
        
        if not approvers:
            raise UserError(_('No approvers found for approval step %s') % step)
        
        self.sudo().write({
            'approval_step': step,
            'approver_ids': [(6, 0, [a.id for a in approvers if a])],
            'last_action_date': fields.Datetime.now(),
            'is_escalated': False,
        })
        
        self._notify_approvers(approvers)
        
        _logger.info(f"Sheet {self.id} step {step}, approvers: {[a.name for a in approvers]}")
    
    def _notify_approvers(self, approvers):
        """Send notifications"""
        self.ensure_one()
        
        for approver in approvers:
            if not approver:
                continue
            
            self.sudo().activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=approver.id,
                summary=_('Expense Report Approval Required'),
                note=_('Please review expense: %s<br/>Amount: %s %s') % (
                    self.name, self.total_amount, self.currency_id.name
                )
            )
            
            template = self.env.ref('hr_expense_multilevel_approval.email_template_approval_request', raise_if_not_found=False)
            if template:
                template.sudo().send_mail(self.id, force_send=False, email_values={'email_to': approver.email})
    
    def _notify_missing_approver(self, missing_role, fallback_role):
        """Notify admin"""
        self.ensure_one()
        
        admin_group = self.env.ref('hr_expense.group_hr_expense_manager', raise_if_not_found=False)
        if admin_group:
            for user in admin_group.users:
                self.sudo().activity_schedule(
                    'mail.mail_activity_data_warning',
                    user_id=user.id,
                    summary=_('Expense: Missing Approver'),
                    note=_('%s missing for %s. Skipped to %s.') % (
                        missing_role, self.employee_id.name, fallback_role
                    )
                )
    
    def _trigger_accounting_process(self):
        """Trigger accounting"""
        self.ensure_one()
        
        config_param = self.env['ir.config_parameter'].sudo()
        auto_create_bill = config_param.get_param('hr_expense_multilevel_approval.auto_create_vendor_bill', 'False')
        
        if auto_create_bill == 'True':
            try:
                self.action_sheet_move_create()
            except Exception as e:
                _logger.error(f"Error creating bill: {str(e)}")
        
        self.message_post(
            body=_('Ready for payment processing.'),
            subject=_('Ready for Payment'),
            subtype_xmlid='mail.mt_comment'
        )
    
    def _finalize_approval(self):
        """Finalize"""
        self.ensure_one()
        
        self.sudo().write({
            'approval_step': 99,
            'approver_ids': [(5, 0, 0)],
            'state': 'approve',
        })
        
        self._log_approval_action('finalize', 'All approvals completed', self.env.user)
        
        self.message_post(
            body=_('✓ Fully approved.'),
            subject=_('Approval Complete'),
            subtype_xmlid='mail.mt_comment'
        )
    
    def action_refuse(self):
        """Refuse"""
        self.ensure_one()
        
        if not self.can_approve:
            raise UserError(_('You do not have permission to refuse.'))
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Refuse Expense Report'),
            'res_model': 'expense.refuse.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('hr_expense_multilevel_approval.view_expense_refuse_wizard_form').id,
            'target': 'new',
            'context': {'default_sheet_id': self.id}
        }
    
    def action_send_back(self):
        """Send back"""
        self.ensure_one()
        
        if not self.can_approve:
            raise UserError(_('You do not have permission.'))
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Request Changes'),
            'res_model': 'expense.sendback.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('hr_expense_multilevel_approval.view_expense_sendback_wizard_form').id,
            'target': 'new',
            'context': {'default_sheet_id': self.id}
        }
    
    def _log_approval_action(self, action, note, user):
        """Log action"""
        self.ensure_one()
        
        self.env['expense.approval.history'].sudo().create({
            'sheet_id': self.id,
            'user_id': user.id,
            'action': action,
            'note': note,
            'approval_step': self.approval_step,
        })
    
    @api.model
    def _cron_escalate_delayed_approvals(self):
        """Cron job"""
        config_param = self.env['ir.config_parameter'].sudo()
        escalation_hours = int(config_param.get_param('hr_expense_multilevel_approval.escalation_hours', '48'))
        
        cutoff_time = fields.Datetime.now() - timedelta(hours=escalation_hours)
        
        sheets_to_escalate = self.search([
            ('state', '=', 'submit'),
            ('approval_step', '>', 0),
            ('last_action_date', '<=', cutoff_time),
            ('is_escalated', '=', False),
        ])
        
        for sheet in sheets_to_escalate:
            try:
                sheet._escalate_approval()
            except Exception as e:
                _logger.error(f"Escalation error: {str(e)}")
    
    def _escalate_approval(self):
        """Escalate"""
        self.ensure_one()
        
        self.sudo().write({'is_escalated': True})
        
        hr_group = self.env.ref('hr_expense.group_hr_expense_manager', raise_if_not_found=False)
        if hr_group:
            for user in hr_group.users:
                self.sudo().activity_schedule(
                    'mail.mail_activity_data_warning',
                    user_id=user.id,
                    summary=_('Expense Escalated'),
                    note=_('Report %s waiting too long. Approvers: %s') % (
                        self.name, ', '.join(self.approver_ids.mapped('name'))
                    )
                )
        
        _logger.warning(f"Escalated sheet {self.id}")