# -*- coding: utf-8 -*-
"""Core math tests for S2-SPACE-008.

Acceptance criteria (work order, verbatim):
1. 样例数据的计算结果与手工计算一致（测试通过）
2. 停用与维修工位不计入分母（测试断言）
3. 月平均出租率按日加权计算（测试通过）

Expected values below are hand-derived from the mock dataset
(package/data_adapter_mock.py docstring); they are written as literals
so a silent change of the data breaks these tests instead of hiding.
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

import pytest

from package import occupancy
from package.data_adapter_mock import MockOccupancyAdapter
from package.models import SpaceType


@pytest.fixture(scope="module")
def adapter() -> MockOccupancyAdapter:
    return MockOccupancyAdapter()


# ---------- AC1: sample data results match hand calculation ----------

def test_day_0603_matches_hand_calculation(adapter):
    """2026-06-03: leased=13, rentable=21 → 13/21 ≈ 0.6190 (hand calc)."""
    res = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 3))
    assert res.leased_count == 13
    assert res.rentable_count == 21
    assert res.ratio == pytest.approx(float(Fraction(13, 21)))
    assert res.ratio_rounded == 0.619


def test_day_0620_matches_hand_calculation(adapter):
    """2026-06-20: maintenance over → rentable=23, leased=16 → 16/23."""
    res = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 20))
    assert res.leased_count == 16
    assert res.rentable_count == 23
    assert res.ratio == pytest.approx(float(Fraction(16, 23)))
    assert res.ratio_rounded == 0.6957


def test_floor_breakdown_matches_hand_calculation(adapter):
    """2026-06-03 by floor: F1 8/8, F2 5/10, F3 0/3; sums equal site level."""
    rows = occupancy.breakdown(adapter, "SITE-A", date(2026, 6, 3), "floor")
    by_floor = {r.scope: r for r in rows}
    assert by_floor["floor:F1"].ratio == pytest.approx(1.0)
    assert by_floor["floor:F2"].ratio == pytest.approx(0.5)
    assert by_floor["floor:F3"].ratio == pytest.approx(0.0)
    # 拆分片之和 = 站点级（口径钉子）
    assert sum(r.leased_count for r in rows) == 13
    assert sum(r.rentable_count for r in rows) == 21


def test_space_type_breakdown_matches_hand_calculation(adapter):
    """2026-06-20 by type: desk 12/19, office 4/4, shared excluded (null).

    dedicated_desk pool = 20 seats (F1×4 + F2×12 + F3×4),
    minus F3-X01 decommissioned = 19 rentable (maintenance over by 6-20).
    """
    rows = occupancy.breakdown(adapter, "SITE-A", date(2026, 6, 20), "space_type")
    by_type = {r.scope: r for r in rows}
    assert by_type["space_type:dedicated_desk"].leased_count == 12
    assert by_type["space_type:dedicated_desk"].rentable_count == 19
    assert by_type["space_type:dedicated_desk"].ratio == pytest.approx(float(Fraction(12, 19)))
    assert by_type["space_type:private_office"].ratio == pytest.approx(1.0)
    assert by_type["space_type:shared"].rentable_count == 0
    assert by_type["space_type:shared"].ratio is None


def test_leased_shared_seats_do_not_change_numbers(adapter):
    """L-005 leases two SHARED seats: counted numbers must not move.

    2026-06-03 with vs without the shared lease: identical result.
    """
    from package.models import Lease

    base = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 3))

    class NoSharedAdapter(MockOccupancyAdapter):
        def leases(self, site_id):
            return [l for l in super().leases(site_id) if l.lease_id != "L-005"]

    alt = occupancy.daily_occupancy(NoSharedAdapter(), "SITE-A", date(2026, 6, 3))
    assert (base.leased_count, base.rentable_count, base.ratio) == \
           (alt.leased_count, alt.rentable_count, alt.ratio)


# ---------- AC2: decommissioned & maintenance stations excluded from denominator ----------

def test_decommissioned_not_in_denominator(adapter):
    """F3-X01 (decommissioned): 8 stations on F3, only 3 rentable on any day."""
    res = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 20))
    # 30 total - 6 shared - 1 decommissioned = 23 (maintenance window over)
    assert res.rentable_count == 23
    assert res.excluded_decommissioned == 1


def test_maintenance_not_in_denominator_during_window(adapter):
    """F2-M01/M02 in maintenance 2026-06-01..06-09: excluded on 6-03."""
    res = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 3))
    assert res.excluded_maintenance == 2
    # 30 - 6 shared - 1 decommissioned - 2 maintenance = 21
    assert res.rentable_count == 21


def test_maintenance_returns_after_window(adapter):
    """6-09 still excluded (window end, inclusive), 6-10 back in the pool."""
    d9 = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 9))
    d10 = occupancy.daily_occupancy(adapter, "SITE-A", date(2026, 6, 10))
    assert d9.excluded_maintenance == 2 and d9.rentable_count == 21
    assert d10.excluded_maintenance == 0 and d10.rentable_count == 23


def test_zero_rentable_returns_none_ratio(adapter):
    """A scope whose entire pool is excluded → ratio None (no div-by-zero)."""
    rows = occupancy.breakdown(adapter, "SITE-A", date(2026, 6, 20), "space_type")
    shared_row = next(r for r in rows if r.scope == "space_type:shared")
    assert shared_row.rentable_count == 0
    assert shared_row.ratio is None


def test_unknown_site_raises(adapter):
    with pytest.raises(KeyError):
        occupancy.daily_occupancy(adapter, "NOPE", date(2026, 6, 3))


# ---------- AC3: monthly average is day-weighted ----------

def test_monthly_average_day_weighted(adapter):
    """June 2026, hand calc:

    days 1-4   (4d): 13/21   (L-001 + L-002; shared lease ignored)
    days 5-9   (5d): 16/21   (+ L-004)
    days 10-18 (9d): 19/23   (+ L-003; maintenance window over)
    days 19-30 (12d): 16/23  (- L-004)

    monthly = (4*13/21 + 5*16/21 + 9*19/23 + 12*16/23) / 30 = 0.7356…
    """
    res = occupancy.monthly_average(adapter, "SITE-A", 2026, 6)
    assert res.days_in_month == 30
    assert res.days_counted == 30 and res.days_excluded == 0

    expected = (
        Fraction(4 * 13, 21) + Fraction(5 * 16, 21)
        + Fraction(9 * 19, 23) + Fraction(12 * 16, 23)
    ) / 30
    assert res.average_ratio == pytest.approx(float(expected), abs=1e-12)
    assert res.average_ratio_rounded == 0.7356


def test_monthly_is_mean_of_daily_ratios_not_station_weighted(adapter):
    """按日加权 = 每天等权。与"按工位·日加权"（sum leased / sum rentable）
    的结果不同，且等于 30 个日值的算术平均。"""
    from package.occupancy import daily_occupancy

    res = occupancy.monthly_average(adapter, "SITE-A", 2026, 6)
    dailies = [daily_occupancy(adapter, "SITE-A", date(2026, 6, d)).ratio
               for d in range(1, 31)]
    plain_mean = sum(dailies) / 30
    assert res.average_ratio == pytest.approx(plain_mean, abs=1e-12)

    # 反例：若按"工位·日"加权会得到不同（更大）的值
    leased_sum = sum(daily_occupancy(adapter, "SITE-A", date(2026, 6, d)).leased_count
                     for d in range(1, 31))
    rentable_sum = sum(daily_occupancy(adapter, "SITE-A", date(2026, 6, d)).rentable_count
                       for d in range(1, 31))
    station_weighted = leased_sum / rentable_sum
    assert res.average_ratio != pytest.approx(station_weighted, abs=1e-9)


def test_monthly_excludes_zero_denominator_days(adapter):
    """A month where the site only has SHARED seats → every day has a
    zero denominator, no day joins the average, result is None."""
    from package.models import Station

    class SharedOnlyAdapter(MockOccupancyAdapter):
        def stations(self, site_id):
            return [Station("S1", site_id, "F1", SpaceType.SHARED)]

    res = occupancy.monthly_average(SharedOnlyAdapter(), "SITE-A", 2026, 6)
    assert res.days_in_month == 30
    assert res.days_counted == 0 and res.days_excluded == 30
    assert res.average_ratio is None
