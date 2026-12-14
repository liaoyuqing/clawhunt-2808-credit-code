# CRM 企业规范化校验与生命周期流转

会员空间平台 CRM 核心对象的企业名称、统一社会信用代码（USCC）、行业代码规范化与校验，以及企业生命周期流转接口。

- 运行时：Python 3.11+、FastAPI、SQLAlchemy 2、Alembic
- 数据库：生产为 PostgreSQL 16；本地默认 SQLite，便于零依赖复跑
- 业务表统一带 `id`、`org_id`、`site_id`、`created_at`、`created_by`、`updated_at`、`deleted_at`
- 不引入任何向境外发送数据的第三方 SDK；配置只从环境变量读取

## 快速开始

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

测试使用内存 SQLite，不依赖外部服务；最后一行预期为 `97 passed`。

## 运行服务

```bash
uvicorn crm.main:app --port 8000
```

默认使用仓库目录下的 `crm_dev.db`（SQLite）并在启动时建表。生产环境：

1. 将环境变量 `CRM_DATABASE_URL` 指向 PostgreSQL 16（DSN 中的口令由部署环境注入，不写入仓库）。
2. 执行 `alembic upgrade head` 建表。
3. 设置 `CRM_AUTO_CREATE=0` 关闭启动期建表，避免绕过迁移。

`/healthz` 返回 `{"status": "ok"}`，可用于存活探针。

## 目录

| 路径 | 作用 |
| --- | --- |
| `crm/validation/normalize.py` | 企业名称规范化纯函数 |
| `crm/validation/uscc.py` | USCC 规范化、GB 32100-2015 校验位、校验 |
| `crm/validation/industry.py` | 行业字典加载与门类/大类校验 |
| `crm/data/industry_gbt4754.json` | GB/T 4754-2017 门类 A-T 与 97 个大类 |
| `crm/lifecycle.py` | 生命周期流转表（数据结构） |
| `crm/services/companies.py` | 创建/更新/流转 service，挂接规范化与校验 |
| `crm/routers/companies.py` | 企业创建、读取、更新接口 |
| `crm/routers/crm_lifecycle.py` | 生命周期流转接口 |
| `alembic/` | PostgreSQL 建表迁移 |
| `tests/` | 参数化测试 |
| `docs/checks/` | 真实命令输出日志 |
| `scripts/api_scenarios.py` | 可复跑的接口验收脚本 |

## 规则表

### 企业名称（`normalize_company_name`）

| 顺序 | 规则 | 示例 |
| --- | --- | --- |
| 1 | NFKC 宽度折叠：全角字母、数字、空格转半角 | `ＡＢＣ公司` → `ABC公司` |
| 2 | 英文括号统一为中文括号 | `某某(北京)公司` → `某某（北京）公司` |
| 3 | 连续空白（含制表符、换行、全角空格）压成一个半角空格 | `某某   科技` → `某某 科技` |
| 4 | 去掉首尾空白 | `  某某公司  ` → `某某公司` |
| 5 | 规范化后长度必须为 2-200，否则 422 `CRM_NAME_INVALID` | `A` → 422 |

该函数是纯函数，线索与合同的企业名称可直接复用，不依赖数据库或请求上下文。

### 统一社会信用代码（`validate_uscc`）

| 步骤 | 规则 |
| --- | --- |
| 规范化 | 去掉所有空格与连字符，统一转大写 |
| 长度 | 必须 18 位 |
| 字符集 | `0123456789ABCDEFGHJKLMNPQRTUWXY`（31 个字符，不含 I、O、Z、S、V） |
| 校验位 | 前 17 位按权重加权求和，模 31 取补，结果 31 记为 0 |
| 失败 | 422 `CRM_USCC_INVALID`，`details` 说明长度、非法字符或期望校验位 |

GB 32100-2015 前 17 位权重：

```text
1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28
```

校验位公式：`check = charset[(31 - sum(weight[i] * index(char[i])) % 31) % 31]`。

### 行业代码（`normalize_industry_code`）

内置字典覆盖 GB/T 4754-2017 的 20 个门类（A-T）和 97 个大类。接受以下形态，其余返回 422 `CRM_INDUSTRY_INVALID`：

| 形态 | 示例 | 说明 |
| --- | --- | --- |
| 门类字母 | `I`、`a` | 大小写不敏感，统一存大写 |
| 两位大类代码 | `65` | 必须在字典的 97 个大类内 |
| 门类 + 大类 | `I65` | 门类与大类必须匹配 |
| 四位行业代码 | `6513` | 前两位必须是已知大类，按大类粒度校验 |

### 生命周期流转

```mermaid
stateDiagram-v2
    [*] --> prospect
    prospect --> signing
    signing --> prospect
    signing --> active
    active --> at_risk
    at_risk --> active
    active --> churned
    at_risk --> churned
    churned --> signing
```

| 当前状态 | 允许目标 | 目标是否必须填原因 |
| --- | --- | --- |
| `prospect` | `signing` | 否 |
| `signing` | `prospect`、`active` | 否 |
| `active` | `at_risk`、`churned` | 是（2-200 字） |
| `at_risk` | `active`、`churned` | 转入 `churned` 时是 |
| `churned` | `signing` | 否 |

流转由 `crm/lifecycle.py` 的 `LIFECYCLE_EDGES` 字典驱动，service 只做一次集合判断，没有逐状态的 if/elif 分支。

- 非法流转：409 `CRM_LIFECYCLE_INVALID_TRANSITION`，`details` 固定包含 `current`、`allowed`、`requested`。
- 转入 `at_risk` / `churned` 未填原因：422 `CRM_LIFECYCLE_REASON_REQUIRED`；原因长度不在 2-200：422 `CRM_LIFECYCLE_REASON_INVALID`。
- 成功：写入 `lifecycle_changed_at`、`lifecycle_reason`，并返回企业最新状态。

409 响应示例：

```json
{
  "code": "CRM_LIFECYCLE_INVALID_TRANSITION",
  "message": "当前状态不允许流转到目标状态",
  "details": {
    "current": "prospect",
    "allowed": ["signing"],
    "requested": "active"
  }
}
```

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/crm/companies` | 创建企业，挂接三项规范化/校验 |
| GET | `/api/crm/companies/{company_id}` | 读取企业 |
| PATCH | `/api/crm/companies/{company_id}` | 更新企业，只校验传入字段 |
| POST | `/api/crm/companies/{company_id}/lifecycle` | 生命周期流转 |
| GET | `/healthz` | 存活检查 |

创建示例：

```json
{"name": "  ＡＢＣ  科技  ", "uscc": " 91350100m000100y43 ", "industry_code": "i65"}
```

返回 201，`name`、`uscc`、`industry_code` 已分别规范化为 `ABC 科技`、`91350100M000100Y43`、`I65`。

错误响应统一为：

```json
{"code": "CRM_USCC_INVALID", "message": "统一社会信用代码校验位不匹配", "details": {}}
```

## 测试与证据

```bash
python -m pytest
python -m pytest --collect-only -q
python scripts/api_scenarios.py
```

`docs/checks/` 中的日志由上述命令在本机真实运行产生：

| 文件 | 内容 |
| --- | --- |
| `01-pytest.log` | 全量测试命令、97 条用例结果与退出码 |
| `02-collect.log` | 用例收集清单与参数化用例数 |
| `03-ac-scenarios.log` | 四条 AC 对应的接口场景与状态码 |

## 设计取舍

- **纯函数优先**：名称、USCC、行业校验均不依赖数据库，线索/合同/企业三条链路共用同一实现。
- **表驱动流转**：新增或调整流转只改 `LIFECYCLE_EDGES`，测试直接读取同一张表。
- **数据库可移植**：模型使用 SQLAlchemy `Uuid`，SQLite 测试与 PostgreSQL 16 生产共用同一套模型；生产 DDL 由 Alembic 管理。
- **无外部依赖**：本单不涉及 Redis 与 pgvector 的读写；未引入消息队列、外部工商核验或第三方 SDK。

## 对接点

- 线索、合同模块直接调用 `crm.validation.normalize.normalize_company_name`，无需经过 HTTP。
- 创建/更新接口要求调用方传入 `org_id`、`site_id`；独立运行时若未传则生成 UUID，接入统一鉴权后应改为从上下文注入。
- 本单不包含企业工商信息外部核验、行业字典维护界面和前端表单。
