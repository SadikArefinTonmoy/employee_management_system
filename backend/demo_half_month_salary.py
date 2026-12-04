"""Offline illustration of the new half-month salary feature. No MySQL needed.
Run: python demo_half_month_salary.py
"""
from datetime import date
from backend.salary_calculations import prorate

wage = {
    'BASIC': 10000,
    'HOUSE': 5000,
    'MEDICAL': 750,
    'TRANSPORT': 450,
    'FOOD': 1800,
}
result = prorate(
    monthly_components=wage,
    month_start=date(2026, 11, 1),
    join_date=date(2026, 11, 1),
    last_day=date(2026, 11, 15),
    method='CALENDAR_DAYS',
)
print('EMPLOYEE MANAGEMENT SYSTEM - HALF-MONTH RESIGNATION DEMO')
print('Month:', result['month_start'])
print('Joining and Last Day:', result['service_start'], 'to', result['service_end'])
print('Monthly Gross:', 'BDT 18,000.00')
print('Payable Days:', result['payable_days'], '/', result['denominator'])
print('Base Final Salary:', f"BDT {result['net']:,.2f}")
print('Note: Add approved overtime and manually reviewed legal/contractual dues to the actual final settlement.')
