# -*- coding: utf-8 -*-
"""口径库（caliber registry）for S2-SPACE-008.

任务书要求「口径写入口径库，驾驶舱与业务看板统一调用本服务」。
本模块即口径库：每个指标的公式、分子分母、排除项、舍入规则以
结构化形式注册于此，并通过 GET /api/v1/calibers 对外输出。
《口径说明.md》与本注册表逐条对应（tests/test_caliber.py 钉住）。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Caliber:
    key: str            # 口径键（对外稳定标识）
    name: str           # 中文名
    formula: str        # 公式
    numerator: str      # 分子定义
    denominator: str    # 分母定义
    exclusions: tuple[str, ...]
    rounding: str


CALIBERS: dict[str, Caliber] = {
    "occupancy_daily": Caliber(
        key="occupancy_daily",
        name="当日出租率（按工位）",
        formula="occupancy(site, date) = 当日已租工位数 ÷ 当日可租工位数",
        numerator="当日租约覆盖（起始日≤当日≤结束日）且类型可计的工位数；"
                  "同一工位同日多份租约只计一次",
        denominator="当日可租工位数 = 总工位数 − 停用工位 − 当日维修窗口内工位 − 共享类型工位",
        exclusions=(
            "停用（decommissioned）工位永久退出可租池",
            "维修（maintenance）工位仅在维修窗口内退出，窗口结束后恢复",
            "共享类型（shared）工位/共享空间一律不计入分子与分母",
        ),
        rounding="保留 4 位小数（round half even）；分母为 0 时返回 null",
    ),
    "occupancy_breakdown": Caliber(
        key="occupancy_breakdown",
        name="出租率拆分（按楼层 / 按空间类型）",
        formula="拆分片出租率 = 该分片当日已租工位数 ÷ 该分片当日可租工位数",
        numerator="与 occupancy_daily 相同，限定在该分片（楼层或空间类型）内",
        denominator="与 occupancy_daily 相同，限定在该分片内",
        exclusions=("与 occupancy_daily 相同；共享类型分片分母为 0，返回 null",),
        rounding="同 occupancy_daily：保留 4 位小数（round half even）；分母为 0 时返回 null。"
                 "一致性约束：同一天各分片分子之和、分母之和分别等于站点级分子与分母",
    ),
    "occupancy_monthly": Caliber(
        key="occupancy_monthly",
        name="月平均出租率（按日加权）",
        formula="月平均 = Σ(当月每日出租率) ÷ 当月有效天数",
        numerator="同 occupancy_daily，逐日计算",
        denominator="同 occupancy_daily，逐日计算；分母为 0 的天为无效天",
        exclusions=("分母为 0 的天不参与平均，计入 days_excluded",),
        rounding="按日加权 = 每天等权的算术平均；不是按工位数加权；保留 4 位小数",
    ),
}


def get_caliber(key: str) -> Caliber:
    return CALIBERS[key]
