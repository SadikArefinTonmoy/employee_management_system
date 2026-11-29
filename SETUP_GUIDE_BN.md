# Employee Management System — বাংলা সেটআপ গাইড

1. ZIP Extract করে `Employee_Management_System` ফোল্ডার VS Code-এ Open করো।
2. PC-তে Python, MySQL Server 8 এবং MySQL Workbench Install করো।
3. MySQL Workbench দিয়ে `sql/01_schema_v1.sql` Run করো। এতে `employee_management_system` নামে database তৈরি হবে।
4. তারপর `sql/02_demo_setup.sql` Run করো (demo factory, W001/W002, salary grade, payroll policy)।
5. `sql/03_create_app_user.sql`-এ **উদাহরণ password আগে বদলে** Workbench-এ Run করো।
6. `.env.example` কপি করে `.env` বানাও। সেখানে একই MySQL password দাও। `APP_SECRET_KEY`-তে `py -c "import secrets;print(secrets.token_hex(32))"` কমান্ডের output দাও।
7. `setup_windows.bat` Run করো; Python packages install হবে।
8. VS Code Terminal-এ `.venv\Scripts\python.exe check_db.py` চালাও।
9. `.venv\Scripts\python.exe create_admin.py` চালিয়ে Admin Username এবং Password তৈরি করো।
10. `run_windows.bat` Run করো। তারপর ব্রাউজারে `http://127.0.0.1:5000` Open করো।

## অর্ধেক মাস কাজ করে চাকরি ছাড়ার হিসাব

Demo W002-এর Joining Date: `2026-11-01`, Monthly Salary: `৳18,000`।

- **Exit Settlement** এ যাও, W002 Select করো, Last Working Day `2026-11-15` দাও।
- No absence হলে Service Days = 15, Divisor = 30। Base Salary = 18,000 × 15 / 30 = **৳9,000**।
- অনুমোদিত Overtime, Leave Encashment ইত্যাদি review করে আলাদা Add করা যাবে; Advance Recovery বা অন্য বৈধ কর্তনও Add করা যাবে।
- Preview যাচাই করে **Finalize Settlement** করলে Employee Status `RESIGNED` হবে। একই মাসে আবার Salary Post করা যাবে না।
- **Payslip** এ গিয়ে Payment Record করা যাবে (এটি শুধু database log; আসল টাকা পাঠানো হয় না)।

**সতর্কতা:** বাংলাদেশের সব প্রতিষ্ঠানের জন্য ৩০ দিন দিয়ে ভাগ করা বাধ্যতামূলক নয়। প্রজেক্টে `CALENDAR_DAYS` এবং `FIXED_30`—দুটো demo policy আছে। বাস্তবে বর্তমান আইন, ছুটি, নোটিশ, প্রাপ্য সুবিধা, গ্র্যাচুইটি ও অনুমোদিত কর্তনের নিয়ম যাচাই করতে হবে।

আরও বিস্তারিত ইংরেজি documentation ও project status: `README.md`।
