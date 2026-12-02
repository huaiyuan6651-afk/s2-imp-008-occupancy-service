# -*- coding: utf-8 -*-
"""Data adapter protocol for the occupancy service.

The production deployment reads stations and leases from PostgreSQL via
SQLAlchemy 2 (work order's unified stack). This delivery ships a mock
adapter with fictional data so the service runs and is testable
standalone, per the work order ("依赖其他工单的接口时，用接口桩或 mock
先行，并在 README 写明对接点").

Integration point (production):
    implement OccupancyDataAdapter backed by SQLAlchemy 2 session
    factories; register it in package.app.create_app(adapter=...).
"""

from __future__ import annotations

import abc
from typing import Iterable

from package.models import Lease, Station


class OccupancyDataAdapter(abc.ABC):
    """Read-side contract for station master data and lease records."""

    @abc.abstractmethod
    def stations(self, site_id: str) -> Iterable[Station]:
        """All stations of a site, regardless of status."""

    @abc.abstractmethod
    def leases(self, site_id: str) -> Iterable[Lease]:
        """All leases of a site (active and historical)."""

    def site_exists(self, site_id: str) -> bool:
        try:
            next(iter(self.stations(site_id)))
        except StopIteration:
            return False
        return True
