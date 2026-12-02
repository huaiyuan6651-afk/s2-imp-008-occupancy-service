# -*- coding: utf-8 -*-
"""Demo: reproduce the three hand-calculation examples from 口径说明.md.

Run from the project root:
    python demo.py
"""

from __future__ import annotations

from datetime import date

from package import occupancy
from package.data_adapter_mock import MockOccupancyAdapter


def fmt(r) -> str:
    ratio = "null" if r.ratio is None else f"{r.ratio:.4f}"
    return (f"{r.scope:<28} 分子={r.leased_count:<3} 分母={r.rentable_count:<3} "
            f"出租率={ratio}  [排除: 共享{r.excluded_shared} 停用{r.excluded_decommissioned} "
            f"维修{r.excluded_maintenance}]")


def main() -> None:
    a = MockOccupancyAdapter()

    print("示例 1：站点级当日出租率（2026-06-03），手工口径 13/21 ≈ 0.6190")
    print(" ", fmt(occupancy.daily_occupancy(a, "SITE-A", date(2026, 6, 3))))
    for row in occupancy.breakdown(a, "SITE-A", date(2026, 6, 3), "floor"):
        print(" ", fmt(row))

    print("\n示例 2：拆分 + 站点级（2026-06-20），手工口径 16/23 ≈ 0.6957")
    print(" ", fmt(occupancy.daily_occupancy(a, "SITE-A", date(2026, 6, 20))))
    for row in occupancy.breakdown(a, "SITE-A", date(2026, 6, 20), "floor"):
        print(" ", fmt(row))
    for row in occupancy.breakdown(a, "SITE-A", date(2026, 6, 20), "space_type"):
        print(" ", fmt(row))

    print("\n示例 3：月平均出租率（2026-06，按日加权），手工口径 ≈ 0.7356")
    m = occupancy.monthly_average(a, "SITE-A", 2026, 6)
    print(f"  days={m.days_in_month} counted={m.days_counted} "
          f"excluded={m.days_excluded} average={m.average_ratio_rounded}")


if __name__ == "__main__":
    main()
