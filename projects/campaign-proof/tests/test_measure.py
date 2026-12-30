from datetime import date, timedelta

import pytest

from campaignproof.measure import expected_sales, measure, quantile

START = date(2026, 1, 1)


def shop(days=134, growth=0.0, lift=0.0, campaign_days=14):
    """Weekend peaks, small repeating ups and downs, and a lift in the last days."""
    result = {}
    for n in range(days):
        day = START + timedelta(days=n)
        value = 1000 * (1.6 if day.weekday() == 4 else 1) * (1 + growth * n) * (1 + 0.04 * ((n * 7) % 5 - 2))
        result[day] = value * (1 + lift if n >= days - campaign_days else 1)
    return result, START + timedelta(days=days - campaign_days), START + timedelta(days=days - 1)


def test_expected_uses_the_same_weekday_only():
    sales = {START + timedelta(days=n): (500 if (START + timedelta(days=n)).weekday() == 4 else 100) for n in range(60)}
    friday = next(d for d in sales if d.weekday() == 4 and d >= START + timedelta(days=40))
    assert expected_sales(sales, START, friday, 1) == {friday: 500}


def test_no_effect_is_not_called_a_success():
    assert measure(*shop()).verdict == "unclear"


def test_real_lift_and_drop_are_found():
    up, down = measure(*shop(lift=0.4)), measure(*shop(lift=-0.4))
    assert (up.verdict, down.verdict) == ("up", "down")
    assert up.lift == pytest.approx(0.4, abs=0.05) and up.low < 0.4 < up.high


def test_steady_growth_is_not_credited_to_the_campaign():
    result = measure(*shop(growth=0.01))
    assert result.actual > result.before * 1.02
    assert abs(result.lift) < 0.04


def test_short_history_gives_no_verdict():
    assert measure(*shop(days=50, lift=1.0)).verdict == "short"


def test_dates_without_orders():
    sales, _, end = shop()
    assert measure(sales, end + timedelta(days=5), end + timedelta(days=9)).verdict == "empty"


def test_other_campaign_days_are_left_out():
    sales, start, end = shop()
    busy = [start - timedelta(days=n) for n in range(1, 8)]
    for day in busy:
        sales[day] *= 3
    assert measure(sales, start, end).lift < -0.2
    assert abs(measure(sales, start, end, busy).lift) < 0.05


def test_quantile():
    assert quantile([3, 1, 2], 0.5) == 2 and quantile([0, 10], 0.25) == 2.5
