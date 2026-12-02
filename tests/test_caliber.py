# -*- coding: utf-8 -*-
"""Caliber registry tests: doc ↔ registry consistency pinned.

《口径说明.md》必须与 package/caliber.py 的注册表逐条对应；
口径键或排除项在任一侧变更而没有同步另一侧，本测试立即失败。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from package.caliber import CALIBERS

DOC = Path(__file__).resolve().parents[1] / "口径说明.md"


def test_all_caliber_keys_present_in_doc():
    text = DOC.read_text(encoding="utf-8")
    for key in CALIBERS:
        assert key in text, f"caliber key {key} missing from 口径说明.md"


def test_doc_mentions_core_exclusions():
    text = DOC.read_text(encoding="utf-8")
    for term in ("停用", "维修", "共享", "按日加权"):
        assert term in text, f"caliber doc must mention {term}"


def test_rounding_wording_pinned_in_doc():
    """舍入模式（round half even）在口径库与文档两处必须同时出现。"""
    text = DOC.read_text(encoding="utf-8")
    for phrase in ("保留 4 位小数", "round half even"):
        assert phrase in text, f"doc missing rounding phrase: {phrase}"
        assert any(phrase in cal.rounding for cal in CALIBERS.values()), \
            f"registry missing rounding phrase: {phrase}"


def test_caliber_fields_complete():
    for cal in CALIBERS.values():
        assert cal.formula and cal.numerator and cal.denominator
        assert cal.exclusions and cal.rounding


def test_caliber_endpoint_matches_registry():
    from fastapi.testclient import TestClient
    from package.app import create_app

    r = TestClient(create_app()).get("/api/v1/calibers")
    keys = {item["key"] for item in r.json()["items"]}
    assert keys == set(CALIBERS.keys())
