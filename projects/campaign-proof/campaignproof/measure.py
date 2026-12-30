"""Did the campaign really raise sales? Plain Python, no statistics library.

"Sales were higher than last week" proves little: weekends, normal ups and
downs, and steady growth all move sales. So this module does three things:

1. Expected sales: for each campaign day, the average of the same weekday in
   the REFERENCE_WEEKS before the campaign.
2. Practice runs: it pretends that a campaign of the same length started on
   every earlier day, and measures the "effect" of each. Nothing happened
   then, so these show how far sales move on their own.
3. Verdict: the real result counts as clear only if it lies outside nearly
   all practice runs.

The average practice result also shows steady growth or decline, and it is
taken out of the campaign's result.
"""

from dataclasses import dataclass
from datetime import timedelta

REFERENCE_WEEKS = 4
MIN_PRACTICE_RUNS = 30
OUTSIDE_SHARE = 0.06  # 3% on each side; chosen with evaluate.py --seed 1


@dataclass
class Result:
    verdict: str                  # up, down, unclear, short (too little history), empty
    days: int = 0
    actual: float = 0.0
    expected: float = 0.0
    lift: float = 0.0             # 0.2 means 20% above expected
    low: float = 0.0              # likely range of the lift
    high: float = 0.0
    practice_runs: int = 0
    before: float = 0.0           # sales in the same number of days before the campaign
    expected_by_day: dict = None

    @property
    def extra(self):
        return self.actual - self.expected

    @property
    def extra_low(self):
        return self.expected * self.low

    @property
    def extra_high(self):
        return self.expected * self.high


def quantile(values, share):
    """The value that this share of the list lies below (with interpolation)."""
    values = sorted(values)
    place = share * (len(values) - 1)
    left = int(place)
    right = min(left + 1, len(values) - 1)
    return values[left] + (values[right] - values[left]) * (place - left)


def expected_sales(sales, first_day, start, days, skip=()):
    """Expected sales for each day, or None if a weekday has too little history."""
    result = {}
    for number in range(days):
        day = start + timedelta(days=number)
        latest = day - timedelta(days=7 * (number // 7 + 1))  # the last same weekday before the start
        past = [latest - timedelta(days=7 * week) for week in range(REFERENCE_WEEKS)]
        known = [sales[d] for d in past if d in sales and d not in skip]
        if len(known) < 2 or past[-1] < first_day:
            return None
        result[day] = sum(known) / len(known)
    return result


def _lift(sales, first_day, start, days, skip):
    expected = expected_sales(sales, first_day, start, days, skip)
    if not expected or sum(expected.values()) <= 0:
        return None
    actual = sum(sales[start + timedelta(days=n)] for n in range(days))
    return actual / sum(expected.values()) - 1


def measure(sales, start, end, other_campaign_days=()):
    """sales: {date: amount} for every day in the file, with 0 on days without sales."""
    if not sales or start > max(sales) or end < min(sales):
        return Result("empty")
    end = min(end, max(sales))
    days = (end - start).days + 1
    skip = set(other_campaign_days)
    window = [start + timedelta(days=n) for n in range(days)]
    if any(day not in sales for day in window):
        return Result("short", days=days)
    actual = sum(sales[day] for day in window)
    before = [start - timedelta(days=n + 1) for n in range(days)]
    before_sales = sum(sales.get(day, 0) for day in before)
    first_day = min(sales)
    expected = expected_sales(sales, first_day, start, days, skip)

    practice, day = [], first_day
    while day + timedelta(days=days) <= start:
        run = [day + timedelta(days=n) for n in range(days)]
        if not skip.intersection(run):
            lift = _lift(sales, first_day, day, days, skip)
            if lift is not None:
                practice.append(lift)
        day += timedelta(days=1)
    if expected is None or sum(expected.values()) <= 0 or len(practice) < MIN_PRACTICE_RUNS:
        return Result("short", days=days, actual=actual, before=before_sales, practice_runs=len(practice))

    # Take steady growth (the usual practice result) out of the comparison.
    usual = 1 + quantile(practice, 0.5)
    expected = {d: value * usual for d, value in expected.items()}
    total = sum(expected.values())
    lift = actual / total - 1
    noise = [(1 + p) / usual - 1 for p in practice]
    low_noise, high_noise = quantile(noise, OUTSIDE_SHARE / 2), quantile(noise, 1 - OUTSIDE_SHARE / 2)
    verdict = "up" if lift > high_noise and lift > 0 else "down" if lift < low_noise and lift < 0 else "unclear"
    # If chance alone moved sales by x, the true lift is (1 + lift) / (1 + x) - 1.
    low, high = (1 + lift) / (1 + high_noise) - 1, (1 + lift) / max(1 + low_noise, 0.01) - 1
    return Result(verdict, days, actual, total, lift, low, high,
                  len(practice), before_sales, expected)
