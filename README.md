# 出租率计算服务（按工位）· S2-SPACE-008

会员空间平台 · Stage ii 数据与权限底座 · 空间与租约模块。

`occupancy(site, date) = 当日已租工位数 ÷ 当日可租工位数`，可租工位不含停用与维修，共享空间不计入；提供按楼层、按空间类型的拆分与按日加权的月平均出租率。口径注册于 `package/caliber.py`（口径库），详细定义与 3 个虚构计算示例见 **[口径说明.md](口径说明.md)**。

> 本仓库全部数据为虚构测试数据，不含任何真实个人信息或企业信息，不出现客户名称。

## 运行与测试

环境：Python 3.11+，依赖 `fastapi`、`uvicorn`、`httpx`/`pytest`（仅测试用）。本服务自带 mock 数据适配器，无需数据库即可运行。

```bash
pip install fastapi uvicorn httpx pytest

# 运行测试（28 项，覆盖全部 3 条验收标准）
python -m pytest tests -v

# 演示：复现《口径说明.md》3 个虚构计算示例
python demo.py

# 启动服务（mock 数据）
uvicorn package.app:app --reload
# Swagger: http://127.0.0.1:8000/docs
```

### 接口一览

| 端点 | 说明 |
|---|---|
| `GET /api/v1/sites/{site_id}/occupancy?date=YYYY-MM-DD` | 站点级当日出租率 |
| `GET /api/v1/sites/{site_id}/occupancy/breakdown?dimension=floor\|space_type&date=…` | 按楼层 / 空间类型拆分 |
| `GET /api/v1/sites/{site_id}/occupancy/monthly?year=2026&month=6` | 月平均（按日加权） |
| `GET /api/v1/calibers` | 口径库全量注册项 |
| `GET /healthz` | 健康检查 |

## 验收标准对照

| 验收标准（工单原文） | 测试 |
|---|---|
| 1. 样例数据的计算结果与手工计算一致（测试通过） | `test_day_0603_matches_hand_calculation`（13/21≈0.6190）、`test_day_0620_matches_hand_calculation`（16/23≈0.6957）、拆分与月平均手工对照 |
| 2. 停用与维修工位不计入分母（测试断言） | `test_decommissioned_not_in_denominator`、`test_maintenance_not_in_denominator_during_window`、`test_maintenance_returns_after_window` |
| 3. 月平均出租率按日加权计算（测试通过） | `test_monthly_average_day_weighted`（精确分数断言 0.7356）、`test_monthly_is_mean_of_daily_ratios_not_station_weighted`（排除"工位·日"加权歧义） |

## 目录结构

```
├── package/
│   ├── models.py            # 领域模型（工位/租约/结果对象）
│   ├── data_adapter.py      # 数据适配器协议（生产环境实现此接口）
│   ├── data_adapter_mock.py # 虚构样例数据（SITE-A，30 工位/5 租约）
│   ├── occupancy.py         # 核心计算（日出租率/拆分/月平均）
│   ├── caliber.py           # 口径库（驾驶舱与看板统一调用）
│   └── app.py               # FastAPI 应用
├── tests/                   # pytest 测试（核心计算/API/口径一致性）
├── 口径说明.md              # 口径文档 + 3 个虚构计算示例
└── demo.py                  # 复现口径文档示例
```

## 生产环境对接（对接点）

任务书统一栈为 SQLAlchemy 2 + PostgreSQL 16。本交付按工单约定以 mock 先行；生产接入只需：

1. 实现 `package.data_adapter.OccupancyDataAdapter`（`stations()` / `leases()` 两个只读方法），数据源为 `stations`（工位主数据，含状态与维修窗口）与 `leases`（租约及租约-工位关联）两张表的会话查询；
2. 在应用工厂注入：`create_app(adapter=PostgresOccupancyAdapter(session_factory))`；
3. 下游 S3-DASH（管理驾驶舱）与业务看板统一调用本服务 HTTP 接口，**不得另行实现口径**；口径定义可编程获取（`GET /api/v1/calibers`）。

字段约定（生产库）：业务表统一含 `id(UUID)/org_id/site_id/created_at/created_by/updated_at/deleted_at`（软删除）；查询侧自动过滤 `deleted_at IS NOT NULL` 的记录。
