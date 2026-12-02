# -*- coding: utf-8 -*-
"""Domain models for the occupancy service.

All data is FICTIONAL test data (work order S2-SPACE-008). No real
personal or company information is used anywhere in this package.

Conventions (from the work order's unified technical agreement):
- soft-delete fields would be provided by the production ORM layer
  (id/org_id/site_id/created_at/...); the mock adapter keeps only the
  fields the occupancy math needs.
- money is not involved in this work order.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


class SpaceType(str, enum.Enum):
    """Workspace type. SHARED spaces are excluded from the occupancy math."""

    DEDICATED_DESK = "dedicated_desk"      # 独立工位
    PRIVATE_OFFICE = "private_office"      # 独立办公室（按工位计）
    SHARED = "shared"                      # 共享工位/共享空间（不计入）


class StationStatus(str, enum.Enum):
    """Lifecycle status of one workstation.

    NORMAL       在用（可租）
    MAINTENANCE  维修中（有维修窗口，窗口内不可租，窗口结束后恢复）
    DECOMMISSIONED  停用（永久退出可租池）
    """

    NORMAL = "normal"
    MAINTENANCE = "maintenance"
    DECOMMISSIONED = "decommissioned"


@dataclass(frozen=True)
class Station:
    """One rentable workstation seat."""

    station_id: str
    site_id: str
    floor: str
    space_type: SpaceType
    status: StationStatus = StationStatus.NORMAL
    maintenance_start: Optional[date] = None
    maintenance_end: Optional[date] = None  # None = 维修窗口未写死结束日


@dataclass(frozen=True)
class Lease:
    """A lease covering a set of stations for a date range (inclusive)."""

    lease_id: str
    site_id: str
    tenant_name: str          # 虚构企业名
    station_ids: frozenset[str]
    start_date: date
    end_date: Optional[date]  # None = 长期有效（未退租）

    def covers(self, day: date) -> bool:
        if day < self.start_date:
            return False
        return self.end_date is None or day <= self.end_date


@dataclass(frozen=True)
class OccupancyResult:
    """Daily occupancy for one scope (site / floor / space type)."""

    scope: str                 # "site:SITE-A" / "floor:F1" / "space_type:dedicated_desk"
    day: date
    leased_count: int          # 分子：当日已租（可计类型）工位数
    rentable_count: int        # 分母：当日可租工位数
    excluded_shared: int       # 因共享类型被排除的工位数
    excluded_decommissioned: int
    excluded_maintenance: int
    ratio: Optional[float]     # leased / rentable；分母为 0 时为 None

    @property
    def ratio_rounded(self) -> Optional[float]:
        return None if self.ratio is None else round(self.ratio, 4)


@dataclass(frozen=True)
class MonthlyOccupancyResult:
    """Month average occupancy, day-weighted (each day counts equally)."""

    scope: str
    year: int
    month: int
    days_in_month: int
    days_counted: int          # 有效天数（分母 > 0 的天）
    days_excluded: int         # 分母为 0、不参与平均的天
    average_ratio: Optional[float]

    @property
    def average_ratio_rounded(self) -> Optional[float]:
        return None if self.average_ratio is None else round(self.average_ratio, 4)
