# -*- coding: utf-8 -*-
"""API tests (FastAPI TestClient, mock adapter)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from package.app import create_app
from package.data_adapter_mock import MockOccupancyAdapter


def client() -> TestClient:
    return TestClient(create_app(adapter=MockOccupancyAdapter()))


def test_healthz():
    r = client().get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_daily_endpoint_values():
    r = client().get("/api/v1/sites/SITE-A/occupancy", params={"date": "2026-06-03"})
    assert r.status_code == 200
    body = r.json()
    assert body["leased_count"] == 13
    assert body["rentable_count"] == 21
    assert body["ratio"] == 0.619
    assert body["excluded_shared"] == 6
    assert body["excluded_maintenance"] == 2
    assert body["excluded_decommissioned"] == 1


def test_breakdown_endpoint():
    r = client().get("/api/v1/sites/SITE-A/occupancy/breakdown",
                     params={"dimension": "floor", "date": "2026-06-20"})
    assert r.status_code == 200
    items = r.json()["items"]
    assert {i["scope"] for i in items} == {"floor:F1", "floor:F2", "floor:F3"}
    assert sum(i["rentable_count"] for i in items) == 23


def test_breakdown_invalid_dimension_422():
    r = client().get("/api/v1/sites/SITE-A/occupancy/breakdown",
                     params={"dimension": "week", "date": "2026-06-20"})
    assert r.status_code == 422


def test_monthly_endpoint():
    r = client().get("/api/v1/sites/SITE-A/occupancy/monthly",
                     params={"year": 2026, "month": 6})
    assert r.status_code == 200
    body = r.json()
    assert body["average_ratio"] == 0.7356
    assert body["days_counted"] == 30
    assert body["caliber"] == "occupancy_monthly"


def test_monthly_invalid_month_422():
    r = client().get("/api/v1/sites/SITE-A/occupancy/monthly",
                     params={"year": 2026, "month": 13})
    assert r.status_code == 422


def test_monthly_invalid_year_422():
    r = client().get("/api/v1/sites/SITE-A/occupancy/monthly",
                     params={"year": 0, "month": 6})
    assert r.status_code == 422


def test_unknown_site_404():
    r = client().get("/api/v1/sites/NOPE/occupancy", params={"date": "2026-06-03"})
    assert r.status_code == 404


def test_bad_date_422():
    r = client().get("/api/v1/sites/SITE-A/occupancy", params={"date": "2026-13-99"})
    assert r.status_code == 422


def test_calibers_endpoint_lists_three_keys():
    r = client().get("/api/v1/calibers")
    assert r.status_code == 200
    keys = {item["key"] for item in r.json()["items"]}
    assert keys == {"occupancy_daily", "occupancy_breakdown", "occupancy_monthly"}
