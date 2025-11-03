{
    'name': 'Multi-Level Expense Approval',
    'version': '18.0.1.0.0',
    'category': 'Human Resources/Expenses',
    'summary': 'Multi-level approval workflow for expense reports with automatic routing',
    'description': """
        Multi-Level Expense Approval Workflow
        ======================================
        
        Automatic approval routing based on employee hierarchy:
        - Staff: Team Leader → Branch Manager → General Director → Accounting
        - Manager: Branch Manager → General Director → Accounting
        - Branch Manager: General Director → Accounting
        
        Features:
        - Automatic approver detection based on hierarchy
        - Complete approval history tracking
        - Email notifications at each step
        - Escalation for delayed approvals
        - Flexible fallback for missing approvers
        - Accounting integration for payment processing
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': [
        'hr_expense',
        'mail',
        'hr',
        'account',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_config_parameter.xml',
        'data/mail_template.xml',
        'data/ir_cron.xml',
        'views/hr_expense_sheet_views.xml',
        'views/expense_approval_history_views.xml',
        'views/res_config_settings_views.xml',
        'views/expense_refuse_wizard_views.xml',
        'views/expense_sendback_wizard_views.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}