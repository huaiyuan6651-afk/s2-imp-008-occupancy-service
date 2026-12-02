# -*- coding: utf-8 -*-
"""Core occupancy math for S2-SPACE-008.

口径（详见根目录《口径说明.md》，注册于 package.caliber.CALIBERS）：

occupancy(site, date) = 当日已租工位数 ÷ 当日可租工位数
  分母（可租工位）不含：
    - 停用（DECOMMISSIONED）工位
    - 维修中（MAINTENANCE，且当日落在维修窗口内）工位
    - 共享类型（SpaceType.SHARED）工位 —— 共享空间不计入
  分子（已租工位）：当日租约覆盖（lease.covers(day)）且属于可计类型的
    工位数；同一工位同日多份租约只计一次。

拆分：按楼层（floor）、按空间类型（space_type），同口径同日计算。

月平均出租率（按日加权）：当月每日出租率的算术平均——每天等权，
不是按工位数加权。分母为 0 的天不参与平均并单独计数。
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Iterable, Optional

from package.data_adapter import OccupancyDataAdapter
from package.models import (
    MonthlyOccupancyResult,
    OccupancyResult,
    SpaceType,
    Station,
    StationStatus,
)

COUNTABLE_TYPES = (SpaceType.DEDICATED_DESK, SpaceType.PRIVATE_OFFICE)


def _in_maintenance(station: Station, day: date) -> bool:
    if station.status is not StationStatus.MAINTENANCE:
        return False
    if station.maintenance_start and day < station.maintenance_start:
        return False
    if station.maintenance_end and day > station.maintenance_end:
        return False
    return True


def _rentable(stations: Iterable[Station], day: date) -> list[Station]:
    """分母候选：非停用、当日不在维修窗口、类型可计。"""
    return [
        s for s in stations
        if s.status is not StationStatus.DECOMMISSIONED
        and s.space_type in COUNTABLE_TYPES
        and not _in_maintenance(s, day)
    ]


def _leased_station_ids(leases: Iterable, day: date) -> set[str]:
    ids: set[str] = set()
    for lease in leases:
        if lease.covers(day):
            ids.update(lease.station_ids)
    return ids


def _count_excluded(stations: Iterable[Station], day: date) -> tuple[int, int, int]:
    stations = list(stations)
    shared = sum(1 for s in stations if s.space_type is SpaceType.SHARED)
    decomm = sum(
        1 for s in stations
        if s.status is StationStatus.DECOMMISSIONED and s.space_type in COUNTABLE_TYPES
    )
    maint = sum(
        1 for s in stations
        if s.space_type in COUNTABLE_TYPES and _in_maintenance(s, day)
    )
    return shared, decomm, maint


def daily_occupancy(adapter: OccupancyDataAdapter, site_id: str,
                    day: date) -> OccupancyResult:
    """站点级当日出租率。site 不存在时抛 KeyError。"""
    stations = list(adapter.stations(site_id))
    if not stations:
        raise KeyError(f"unknown site: {site_id}")

    rentable = _rentable(stations, day)
    rentable_ids = {s.station_id for s in rentable}
    leased_ids = _leased_station_ids(adapter.leases(site_id), day)
    leased_count = len(leased_ids & rentable_ids)
    shared, decomm, maint = _count_excluded(stations, day)

    ratio: Optional[float] = None
    if rentable:
        ratio = leased_count / len(rentable)

    return OccupancyResult(
        scope=f"site:{site_id}", day=day,
        leased_count=leased_count, rentable_count=len(rentable),
        excluded_shared=shared, excluded_decommissioned=decomm,
        excluded_maintenance=maint, ratio=ratio,
    )


def breakdown(adapter: OccupancyDataAdapter, site_id: str, day: date,
              dimension: str) -> list[OccupancyResult]:
    """按楼层（dimension="floor"）或空间类型（dimension="space_type"）拆分。

    同一天各分片之和 = 站点级分子/分母（tests/test_occupancy.py 钉住）。
    dimension 非法时抛 ValueError。
    """
    stations = list(adapter.stations(site_id))
    if not stations:
        raise KeyError(f"unknown site: {site_id}")

    groups: dict[str, list[Station]]
    if dimension == "floor":
        keys = sorted({s.floor for s in stations})
        groups = {k: [s for s in stations if s.floor == k] for k in keys}
    elif dimension == "space_type":
        keys = sorted(t.value for t in SpaceType)
        groups = {
            k: [s for s in stations if s.space_type is SpaceType(k)]
            for k in keys
        }
    else:
        raise ValueError("dimension must be 'floor' or 'space_type'")

    leases = adapter.leases(site_id)
    results: list[OccupancyResult] = []
    for key in keys:
        grp = groups[key]
        rentable = _rentable(grp, day)
        rentable_ids = {s.station_id for s in rentable}
        leased_count = len(_leased_station_ids(leases, day) & rentable_ids)
        shared, decomm, maint = _count_excluded(grp, day)
        ratio = leased_count / len(rentable) if rentable else None
        results.append(OccupancyResult(
            scope=f"{dimension}:{key}", day=day,
            leased_count=leased_count, rentable_count=len(rentable),
            excluded_shared=shared, excluded_decommissioned=decomm,
            excluded_maintenance=maint, ratio=ratio,
        ))
    return results


def monthly_average(adapter: OccupancyDataAdapter, site_id: str,
                    year: int, month: int) -> MonthlyOccupancyResult:
    """月平均出租率：当月每日出租率的算术平均（按日加权，每天等权）。

    分母为 0 的天不参与平均，计入 days_excluded。
    """
    days_in_month = calendar.monthrange(year, month)[1]
    ratios: list[float] = []
    excluded = 0
    for d in range(1, days_in_month + 1):
        day = date(year, month, d)
        res = daily_occupancy(adapter, site_id, day)
        if res.ratio is None:
            excluded += 1
        else:
            ratios.append(res.ratio)

    avg: Optional[float] = None
    if ratios:
        avg = sum(ratios) / len(ratios)

    return MonthlyOccupancyResult(
        scope=f"site:{site_id}", year=year, month=month,
        days_in_month=days_in_month, days_counted=len(ratios),
        days_excluded=excluded, average_ratio=avg,
    )
