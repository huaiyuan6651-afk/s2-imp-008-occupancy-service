# -*- coding: utf-8 -*-
"""FastAPI application for the occupancy service (S2-SPACE-008).

Run (mock data, no database needed):
    uvicorn package.app:app --reload

Production wiring (对接点，见 README):
    from package.app import create_app
    from my_db_adapter import PostgresOccupancyAdapter
    app = create_app(adapter=PostgresOccupancyAdapter(session_factory))
"""

from __future__ import annotations

from datetime import date

from fastapi import FastAPI, HTTPException, Query

from package import occupancy
from package.caliber import CALIBERS
from package.data_adapter import OccupancyDataAdapter
from package.data_adapter_mock import MockOccupancyAdapter
from package.models import OccupancyResult


def create_app(adapter: OccupancyDataAdapter | None = None) -> FastAPI:
    """App factory. Defaults to the fictional mock adapter."""
    adapter = adapter or MockOccupancyAdapter()

    app = FastAPI(
        title="Occupancy Service (S2-SPACE-008)",
        description="出租率计算服务（按工位）—— 口径唯一提供方，"
                    "驾驶舱与业务看板统一调用本服务。",
        version="1.0.0",
    )

    def _parse_date(value: str) -> date:
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise HTTPException(status_code=422, detail="date must be YYYY-MM-DD")

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok", "service": "occupancy", "version": "1.0.0"}

    @app.get("/api/v1/sites/{site_id}/occupancy")
    def site_occupancy(site_id: str, day: str = Query(alias="date")) -> dict:
        d = _parse_date(day)
        try:
            res = occupancy.daily_occupancy(adapter, site_id, d)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"unknown site: {site_id}")
        return _result_to_dict(res)

    @app.get("/api/v1/sites/{site_id}/occupancy/breakdown")
    def site_occupancy_breakdown(site_id: str, dimension: str,
                                 day: str = Query(alias="date")) -> dict:
        d = _parse_date(day)
        if dimension not in ("floor", "space_type"):
            raise HTTPException(status_code=422,
                                detail="dimension must be 'floor' or 'space_type'")
        try:
            rows = occupancy.breakdown(adapter, site_id, d, dimension)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"unknown site: {site_id}")
        return {"site_id": site_id, "day": d.isoformat(), "dimension": dimension,
                "items": [_result_to_dict(r) for r in rows]}

    @app.get("/api/v1/sites/{site_id}/occupancy/monthly")
    def site_occupancy_monthly(site_id: str, year: int = Query(ge=1, le=9999),
                               month: int = Query(ge=1, le=12)) -> dict:
        try:
            res = occupancy.monthly_average(adapter, site_id, year, month)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"unknown site: {site_id}")
        return {
            "site_id": site_id,
            "year": res.year, "month": res.month,
            "days_in_month": res.days_in_month,
            "days_counted": res.days_counted,
            "days_excluded": res.days_excluded,
            "average_ratio": res.average_ratio_rounded,
            "caliber": "occupancy_monthly",
        }

    @app.get("/api/v1/calibers")
    def list_calibers() -> dict:
        return {"items": [vars(c) | {} for c in CALIBERS.values()]}

    return app


def _result_to_dict(res: OccupancyResult) -> dict:
    return {
        "scope": res.scope,
        "day": res.day.isoformat(),
        "leased_count": res.leased_count,
        "rentable_count": res.rentable_count,
        "excluded_shared": res.excluded_shared,
        "excluded_decommissioned": res.excluded_decommissioned,
        "excluded_maintenance": res.excluded_maintenance,
        "ratio": res.ratio_rounded,
    }


app = create_app()
