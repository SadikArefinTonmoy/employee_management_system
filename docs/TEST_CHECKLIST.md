# On-device integration test checklist

**Run only on fictional local demo data.** Start MySQL and Flask; do not execute `DROP DATABASE` against real records.

- [ ] `sql/01_schema_v1.sql` completes in MySQL Workbench and shows **26** tables.
- [ ] `sql/02_demo_setup.sql` creates W001 and W002 with salary grade and policy.
- [ ] `check_db.py` succeeds.
- [ ] `create_admin.py` creates login; password is NOT stored in plain text.
- [ ] Login works and incorrect password is rejected.
- [ ] Department: add, rename, deactivate/reactivate; reject duplicate name.
- [ ] Worker: add, search, edit, deactivate; reject duplicate worker code.
- [ ] Shift: add/assign/close, reject overlapping current assignment.
- [ ] Salary setup: see grade/version/assignment/policy; create a new grade and assignment.
- [ ] Attendance: enter PRESENT, ABSENT, HALF_DAY for different days; repeated day updates rather than duplicates.
- [ ] Overtime: create request; approve 360 minutes; confirm preview OT amount at configured hourly rate.
- [ ] Leave: create and approve unpaid leave; confirm salary reduces and no day is counted twice as unpaid.
- [ ] Payroll: generate worker monthly DRAFT; review salary item lines; finalize; partial payment then remaining payment; reject overpayment and duplicate finalization.
- [ ] Final settlement: W002, last day 2026-11-15 → 15 days, BDT 9,000 from BDT 18,000 monthly (no recorded unpaid day).
- [ ] Final settlement: add leave encashment +1,000 and advance recovery -500; preview = BDT 9,500; approved 6-hour OT adds BDT 600 → 10,100.
- [ ] Finalize exit: worker becomes RESIGNED; final payslip accessible; regular November payroll rejected for the same worker.
- [ ] Exiting employee can no longer generate attendance after last working day.
- [ ] Try to open another exit for same worker → blocked by unique constraint/status.
- [ ] Complaint: create and update review status.
- [ ] Compliance: create rule, create manual alert and mark resolved.
- [ ] Audit log: see meaningful changes and actor.
- [ ] Permissions: HR cannot post payments; Accounts cannot edit workers; CSRF POST without token fails.
- [ ] SQL queries `sql/05_sql_queries_for_viva.sql` work and show joins, grouping, subqueries.
- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] Commit code to shared GitHub and confirm all three members can run the project.

**Limitations to report:** No real attendance hardware, no live MFS/bank, no fully automated law-compliant final dues, no built-in full deployment security review. MySQL + browser integration still needs on-device testing.
