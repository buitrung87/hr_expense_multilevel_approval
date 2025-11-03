# hr_expense_multilevel_approval

Multi-level approval workflow for Odoo 18 Expenses (hr_expense):

- Staff → Team Leader/Manager → Branch Manager → General Director → Accounting (payment)
- Manager → Branch Manager → General Director → Accounting (payment)
- Branch Manager → General Director → Accounting (payment)

Key features:
- Adds fields: `approval_step` (Integer), `approver_ids` (Many2many res.users), `approval_history_ids` (One2many log).
- Determines approver chain from employee hierarchy (`parent_id` chain) with fallbacks and notifications.
- Buttons: Submit, Approve, Refuse, Send Back with notes and email notifications.
- Final step assigns accounting group users; optionally auto-create vendor bill vs only create payment request.
- Record rules restrict approval to designated approvers.
- Configurable defaults: Default GD approver, escalation hours, enable/disable cron, auto-create vendor bills.

## Installation
1. Copy folder to: `/opt/odoo18/custom/addons/hr_expense_multilevel_approval`
2. `sudo chown -R odoo:odoo /opt/odoo18/custom/addons/hr_expense_multilevel_approval`
3. Update Apps list in Odoo.
4. Install module: `hr_expense_multilevel_approval`.
5. Configure at: Settings → Expenses:
   - Default GD approver
   - Escalation hours
   - Enable cron escalation
   - Auto-create vendor bill

## Manual Test Steps
- Create employees with parent chain (Employee → Manager → Branch Manager → GD).
- Create expenses and an expense sheet.
- Submit: sheet shows state "To Approve", `approval_step` set based on role.
- As current approver, click Approve; watch next approver_id assignment and email.
- Refuse: sheet goes to refused; Send Back: sheet returns to draft.
- After GD approval, accounting group becomes approver; if auto-create vendor bill enabled, moves are created.
- Try missing manager: see fallback assignment to higher parent; admin notified.

## Automated Tests
Run:
```bash
python3 -m pytest addons/hr_expense_multilevel_approval/tests
```

## Compatibility
- Odoo 18
- Python 3.11+
- PostgreSQL v13+

## Safety & Operations
- Cron escalation can be enabled/disabled.
- Audit logs are kept; records not deleted.
- Concurrency-safe with `sudo()` and explicit domain checks on approvers.