"""Financial calculations with Decimal. Educational policy engine, not legal advice."""
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

MONEY = Decimal('0.01')


def cash(value):
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def month_bounds(value):
    """Accept YYYY-MM, return inclusive first and last date."""
    year, month = map(int, value.split('-'))
    if not (1900 <= year <= 2100 and 1 <= month <= 12):
        raise ValueError('Invalid salary month')
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def overlap_days(a, b, lo, hi):
    start, end = max(a, lo), min(b, hi)
    return max(0, (end - start).days + 1)


def date_span(start, end):
    n = (end - start).days + 1
    return (start + timedelta(days=i) for i in range(max(0, n)))


def prorate(monthly_components, month_start, join_date, last_day=None,
            method='CALENDAR_DAYS', absences=None, overtime_minutes=0,
            overtime_hourly_rate=0, adjustments=None):
    """Calculate with service calendar dates INCLUDING weekends/holidays.

    Recorded ABSENT days reduce by 1; HALF_DAY by .5. Approved unpaid leave
    can be passed as a date->fraction dictionary. Deduplicate by MAX, not SUM.
    Fixed-30 caps whole-month service days at 30 to avoid >100% full wages.
    Output captures the rule and line items for a reproducible payment snapshot.
    """
    if method not in ('CALENDAR_DAYS', 'FIXED_30'):
        raise ValueError('Unknown proration policy')
    month_end = date(month_start.year, month_start.month,
                     calendar.monthrange(month_start.year, month_start.month)[1])
    start, end = max(month_start, join_date), min(last_day or month_end, month_end)
    if end < start:
        raise ValueError('Employee has no service days in this month')
    denominator = calendar.monthrange(month_start.year, month_start.month)[1] if method == 'CALENDAR_DAYS' else 30
    service_days = (end - start).days + 1
    absent = {}
    for day, qty in (absences or {}).items():
        if start <= day <= end:
            absent[day] = min(Decimal('1'), max(Decimal('0'), Decimal(str(qty))))
    unpaid = sum(absent.values(), Decimal('0'))
    credited_days = Decimal(denominator) if (method=='FIXED_30' and start==month_start and end==month_end) else min(Decimal(service_days),Decimal(denominator))
    payable = max(Decimal('0'), credited_days - unpaid)
    if overtime_minutes < 0:
        raise ValueError('Overtime minutes cannot be negative')
    rate = Decimal(str(overtime_hourly_rate))
    if rate < 0:
        raise ValueError('Overtime hourly rate cannot be negative')
    if overtime_minutes and not rate:
        raise ValueError('Approved overtime exists, but hourly rate is not configured')
    ratio = payable / Decimal(denominator)
    items = []
    for code, amount in monthly_components.items():
        monthly = Decimal(str(amount))
        if monthly < 0:
            raise ValueError(f'Negative wage component: {code}')
        items.append({'type': 'EARNING', 'code': code, 'amount': cash(monthly * ratio),
                      'description': f'{code}: {payable}/{denominator} payable days'})
    if overtime_minutes:
        items.append({'type': 'EARNING', 'code': 'OVERTIME',
                      'amount': cash(Decimal(overtime_minutes) * rate / Decimal(60)),
                      'description': f'{overtime_minutes} approved minutes at {cash(rate)} BDT/hour'})
    for adjustment in adjustments or []:
        kind = adjustment['item_type']
        if kind not in ('EARNING','DEDUCTION'):
            raise ValueError('Invalid settlement component')
        amt = cash(adjustment['amount'])
        if amt < 0:
            raise ValueError('Negative settlement component')
        items.append({'type': kind, 'code': adjustment['item_code'],
                      'amount': amt, 'description': adjustment['description']})
    gross = cash(sum((r['amount'] for r in items if r['type']=='EARNING'), Decimal('0')))
    deduct = cash(sum((r['amount'] for r in items if r['type']=='DEDUCTION'), Decimal('0')))
    if deduct > gross:
        raise ValueError('Total deductions exceed earnings: review adjustments before finalizing')
    return {
        'month_start': month_start, 'month_end': month_end, 'service_start': start,
        'service_end': end, 'service_days': service_days, 'unpaid_days': unpaid,
        'payable_days': payable, 'denominator': denominator, 'policy': method,
        'items': items, 'gross': gross, 'deductions': deduct, 'net': cash(gross-deduct),
    }
