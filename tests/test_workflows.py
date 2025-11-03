# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestHrExpenseMultilevelApproval(TransactionCase):
    def setUp(self):
        super().setUp()
        self.env = self.env(context=dict(self.env.context, tracking_disable=True))
        Users = self.env['res.users']
        Employees = self.env['hr.employee']
        # Create users
        self.user_staff = Users.create({'name': 'Staff User', 'login': 'staff@example.com'})
        self.user_manager = Users.create({'name': 'Manager User', 'login': 'manager@example.com'})
        self.user_branch = Users.create({'name': 'Branch Manager', 'login': 'branch@example.com'})
        self.user_gd = Users.create({'name': 'GD User', 'login': 'gd@example.com'})
        self.user_account = Users.create({'name': 'Account User', 'login': 'account@example.com'})

        # Create employees and hierarchy
        self.emp_staff = Employees.create({'name': 'Staff Emp', 'user_id': self.user_staff.id})
        self.emp_manager = Employees.create({'name': 'Manager Emp', 'user_id': self.user_manager.id})
        self.emp_branch = Employees.create({'name': 'Branch Emp', 'user_id': self.user_branch.id})
        self.emp_gd = Employees.create({'name': 'GD Emp', 'user_id': self.user_gd.id})

        # Hierarchy: staff -> manager -> branch -> gd
        self.emp_staff.parent_id = self.emp_manager.id
        self.emp_manager.parent_id = self.emp_branch.id
        self.emp_branch.parent_id = self.emp_gd.id

        # Configure settings
        settings = self.env['res.config.settings'].create({
            'ml_default_gd_user_id': self.user_gd.id,
            'ml_escalation_hours': 24,
            'ml_enable_cron': True,
            'ml_create_vendor_bill': False,
        })
        settings.execute()

        # Create expense sheet
        self.sheet = self.env['hr.expense.sheet'].create({
            'name': 'Test Sheet',
            'employee_id': self.emp_staff.id,
        })

    def test_staff_workflow_full(self):
        self.sheet.action_ml_submit()
        self.assertEqual(self.sheet.ml_state, 'to_approve')
        self.assertEqual(self.sheet.approval_step, 1)
        self.assertTrue(self.user_manager in self.sheet.approver_ids)

        # Approve step 1 (manager)
        self.sheet.with_user(self.user_manager).action_ml_approve()
        self.assertEqual(self.sheet.approval_step, 2)
        self.assertTrue(self.user_branch in self.sheet.approver_ids)

        # Approve step 2 (branch)
        self.sheet.with_user(self.user_branch).action_ml_approve()
        self.assertEqual(self.sheet.approval_step, 3)
        self.assertTrue(self.user_gd in self.sheet.approver_ids)

        # Approve step 3 (gd)
        self.sheet.with_user(self.user_gd).action_ml_approve()
        self.assertEqual(self.sheet.ml_state, 'to_pay')
        self.assertEqual(self.sheet.approval_step, 4)

    def test_send_back(self):
        self.sheet.action_ml_submit()
        self.sheet.with_user(self.user_manager).action_ml_send_back(note="Need more info")
        self.assertEqual(self.sheet.ml_state, 'draft')
        self.assertEqual(self.sheet.approval_step, 0)

    def test_refuse(self):
        self.sheet.action_ml_submit()
        self.sheet.with_user(self.user_manager).action_ml_refuse(note="Invalid")
        self.assertEqual(self.sheet.ml_state, 'refused')

    def test_missing_manager_fallback(self):
        # Remove manager
        self.emp_staff.parent_id = False
        self.sheet.action_ml_submit()
        # Should fallback to GD default approver
        self.assertIn(self.user_gd, self.sheet.approver_ids)