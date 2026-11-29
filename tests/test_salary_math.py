"""Pure calculation unit tests - no database required."""
from datetime import date
from decimal import Decimal
import unittest

from salary_math import cash, prorate, month_bounds

WAGES={'BASIC':10000, 'HOUSE':5000, 'MEDICAL':750, 'TRANSPORT':450, 'FOOD':1800}


class TestSalaryProration(unittest.TestCase):
    def test_half_month_november(self):
        p=prorate(WAGES,date(2026,11,1),date(2026,1,1),date(2026,11,15))
        self.assertEqual(p['service_days'],15)
        self.assertEqual(p['net'],Decimal('9000.00'))
        self.assertEqual(p['payable_days'],15)

    def test_partial_joining_and_exit(self):
        p=prorate(WAGES,date(2026,11,1),date(2026,11,7),date(2026,11,15))
        self.assertEqual(p['service_days'],9)
        self.assertEqual(p['net'],Decimal('5400.00'))

    def test_absent_halfday_and_unpaid(self):
        p=prorate(WAGES,date(2026,11,1),date(2026,10,1),date(2026,11,15),
                  absences={date(2026,11,4):1,date(2026,11,9):Decimal('.5')})
        self.assertEqual(p['payable_days'],Decimal('13.5'))
        self.assertEqual(p['net'],Decimal('8100.00'))

    def test_ot_and_manual_dues(self):
        p=prorate(WAGES,date(2026,11,1),date(2026,1,1),date(2026,11,15),
                  overtime_minutes=360,overtime_hourly_rate=100,adjustments=[
                      {'item_type':'EARNING','item_code':'LEAVE','description':'Reviewed leave due','amount':1000},
                      {'item_type':'DEDUCTION','item_code':'ADV','description':'Advance','amount':500}])
        self.assertEqual(p['gross'],Decimal('10600.00'))
        self.assertEqual(p['deductions'],Decimal('500.00'))
        self.assertEqual(p['net'],Decimal('10100.00'))

    def test_calendar_vs_fixed_divisor(self):
        cal=prorate(WAGES,date(2026,1,1),date(2026,1,1),date(2026,1,15),'CALENDAR_DAYS')
        fixed=prorate(WAGES,date(2026,1,1),date(2026,1,1),date(2026,1,15),'FIXED_30')
        self.assertEqual(cal['net'],Decimal('8709.67'))
        self.assertEqual(fixed['net'],Decimal('9000.00'))
        full=prorate(WAGES,date(2026,1,1),date(2026,1,1),method='FIXED_30')
        self.assertEqual(full['net'],Decimal('18000.00'))

    def test_full_february_fixed30_not_underpaid(self):
        p=prorate(WAGES,date(2026,2,1),date(2026,1,1),method='FIXED_30')
        self.assertEqual(p['net'],Decimal('18000.00'))

    def test_february(self):
        a=prorate(WAGES,date(2028,2,1),date(2028,2,1),date(2028,2,14))
        self.assertEqual(a['denominator'],29)
        self.assertEqual(a['net'],Decimal('8689.66'))

    def test_no_service_days(self):
        with self.assertRaises(ValueError):
            prorate(WAGES,date(2026,11,1),date(2026,12,1))

    def test_bad_overtime_config(self):
        with self.assertRaises(ValueError):
            prorate(WAGES,date(2026,11,1),date(2026,11,1),overtime_minutes=60)

    def test_excess_deduction_rejected(self):
        with self.assertRaises(ValueError):
            prorate(WAGES,date(2026,11,1),date(2026,11,1),date(2026,11,1),adjustments=[
                {'item_type':'DEDUCTION','item_code':'TEST','description':'Excess','amount':15000}])

    def test_month_parser(self):
        self.assertEqual(month_bounds('2026-11'),(date(2026,11,1),date(2026,11,30)))
        with self.assertRaises(ValueError):month_bounds('2026-13')

if __name__=='__main__': unittest.main()
