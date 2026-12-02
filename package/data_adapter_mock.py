# -*- coding: utf-8 -*-
"""Mock data adapter with FICTIONAL data for S2-SPACE-008.

Site "SITE-A"（虚构：云创大厦示范站点）has 30 workstations on 3 floors:

  F1 (10): F1-D01..F1-D04 dedicated_desk, F1-O01..F1-O04 private_office,
           F1-S01..F1-S02 shared
  F2 (12): F2-D01..F2-D10 dedicated_desk,
           F2-M01..F2-M02 dedicated_desk IN MAINTENANCE 2026-06-01..2026-06-09
  F3 ( 8): F3-D01..F3-D03 dedicated_desk, F3-X01 DECOMMISSIONED,
           F3-S01..F3-S04 shared

Shared stations (6) never enter the occupancy math. On 2026-06-03:
rentable = 30 - 6 shared - 1 decommissioned - 2 in-maintenance = 21.

Five FICTIONAL leases (tenant names are made-up companies):
  L-001 云码科技   F1-D01..D04, F1-O01..O04 (8) 2026-05-01..2026-08-31
  L-002 星图设计   F2-D01..D05            (5) 2026-06-01..2026-06-30
  L-003 蓝湾咨询   F2-D06..D08            (3) 2026-06-10..2026-07-31
  L-004 南山生物   F3-D01..D03            (3) 2026-06-05..2026-06-18
  L-005 白泽传媒   F3-S01, F3-S02 (shared)(2) 2026-06-01..2026-08-31

L-005 leases shared seats on purpose: the counted numbers must NOT
change because of it (pinned by tests).
"""

from __future__ import annotations

from datetime import date

from package.data_adapter import OccupancyDataAdapter
from package.models import Lease, SpaceType, Station, StationStatus


def _station(sid: str, floor: str, stype: SpaceType,
             status: StationStatus = StationStatus.NORMAL,
             m_start=None, m_end=None) -> Station:
    return Station(
        station_id=sid, site_id="SITE-A", floor=floor,
        space_type=stype, status=status,
        maintenance_start=m_start, maintenance_end=m_end,
    )


class MockOccupancyAdapter(OccupancyDataAdapter):
    """In-memory adapter; the dataset doubles as the sample data set."""

    SITE_ID = "SITE-A"

    def __init__(self) -> None:
        self._stations: list[Station] = [
            # F1: 4 desks + 4 private offices + 2 shared
            *(_station(f"F1-D{i:02d}", "F1", SpaceType.DEDICATED_DESK) for i in range(1, 5)),
            *(_station(f"F1-O{i:02d}", "F1", SpaceType.PRIVATE_OFFICE) for i in range(1, 5)),
            _station("F1-S01", "F1", SpaceType.SHARED),
            _station("F1-S02", "F1", SpaceType.SHARED),
            # F2: 10 desks + 2 desks under maintenance (2026-06-01..2026-06-09)
            *(_station(f"F2-D{i:02d}", "F2", SpaceType.DEDICATED_DESK) for i in range(1, 11)),
            _station("F2-M01", "F2", SpaceType.DEDICATED_DESK, StationStatus.MAINTENANCE,
                     date(2026, 6, 1), date(2026, 6, 9)),
            _station("F2-M02", "F2", SpaceType.DEDICATED_DESK, StationStatus.MAINTENANCE,
                     date(2026, 6, 1), date(2026, 6, 9)),
            # F3: 3 desks + 1 decommissioned + 4 shared
            *(_station(f"F3-D{i:02d}", "F3", SpaceType.DEDICATED_DESK) for i in range(1, 4)),
            _station("F3-X01", "F3", SpaceType.DEDICATED_DESK, StationStatus.DECOMMISSIONED),
            *(_station(f"F3-S{i:02d}", "F3", SpaceType.SHARED) for i in range(1, 5)),
        ]
        self._leases: list[Lease] = [
            Lease("L-001", "SITE-A", "云码科技",
                  frozenset({"F1-D01", "F1-D02", "F1-D03", "F1-D04",
                             "F1-O01", "F1-O02", "F1-O03", "F1-O04"}),
                  date(2026, 5, 1), date(2026, 8, 31)),
            Lease("L-002", "SITE-A", "星图设计",
                  frozenset({f"F2-D{i:02d}" for i in range(1, 6)}),
                  date(2026, 6, 1), date(2026, 6, 30)),
            Lease("L-003", "SITE-A", "蓝湾咨询",
                  frozenset({f"F2-D{i:02d}" for i in range(6, 9)}),
                  date(2026, 6, 10), date(2026, 7, 31)),
            Lease("L-004", "SITE-A", "南山生物",
                  frozenset({"F3-D01", "F3-D02", "F3-D03"}),
                  date(2026, 6, 5), date(2026, 6, 18)),
            Lease("L-005", "SITE-A", "白泽传媒",
                  frozenset({"F3-S01", "F3-S02"}),
                  date(2026, 6, 1), date(2026, 8, 31)),
        ]

    def stations(self, site_id: str):
        return [s for s in self._stations if s.site_id == site_id]

    def leases(self, site_id: str):
        return [l for l in self._leases if l.site_id == site_id]

    def site_exists(self, site_id: str) -> bool:
        return site_id == self.SITE_ID
