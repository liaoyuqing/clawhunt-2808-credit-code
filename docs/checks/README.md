# 证据日志

本目录存放真实命令输出，供审查者逐条复核。生成环境：Windows、PowerShell、Python 3.11.9、pytest 9.2.0、SQLAlchemy 2.0.36、psycopg 3.2.3、Alembic 1.14.0。运行对象是真实 PostgreSQL 16 测试实例：`SELECT version()` 为 `PostgreSQL 16.16 on x86_64-pc-linux-gnu, compiled by gcc (GCC) 12.3.0 20230508 (Anolis OS 12.3.0-15), 64-bit`，`pg_extension` 含 `vector 0.8.7`。测试连接的是库 `dazi_test16` 中本次运行创建的独立 schema `clawhunt_2808`（通过 `CRM_DATABASE_URL` 的 `options=-csearch_path%3Dclawhunt_2808` 指定），没有使用 SQLite、fakeredis、mock 或仅离线 DDL。连接地址与口令不写入仓库；日志只保留脱敏后的库名、schema、服务端版本与退出码。

| 文件 | 生成命令 | 关键结果 |
| --- | --- | --- |
| `01-pytest.log` | 删除并重建空 schema `clawhunt_2808` 后直接执行 `python -m pytest --no-header -q -p no:asyncio`（不手工迁移，由夹具迁移） | `97 passed`，`EXIT=0` |
| `02-collect.log` | `python -m pytest --collect-only -q --no-header -p no:asyncio -p no:randomly` | 97 条用例及参数化 id（仅收集，不连库） |
| `03-ac-scenarios.log` | `python scripts/api_scenarios.py`（同一 PG16 schema） | 首行 `DB: PostgreSQL 16.16 (backend=postgresql)`，四条 AC 的实际状态码与错误码，`EXIT=0` |
| `04-postgres-ddl.log` | `CRM_DATABASE_URL=postgresql+psycopg:// python -m alembic upgrade head --sql` | PostgreSQL 方言离线 DDL（保留作对照，不作为运行证据） |
| `05-pg16-migrate-pytest.log` | 删除并重建空 schema 后依次执行 `python -m alembic upgrade head`、`python -m alembic current`、`python -m pytest --no-header -q -p no:asyncio` | 迁移日志 `Running upgrade  -> 0001_create_companies, Create the companies table.`，`alembic current` 为 `0001_create_companies (head)`，`97 passed`，`EXIT=0` |
| `06-pg16-fixture.log` | 删除并重建空 schema 后查询 schema 内对象 → 直接 `python -m pytest --no-header -q -p no:asyncio` → 再次查询 | 迁移前 schema 内 `companies` 与 `alembic_version` 均为 ABSENT；夹具自动迁移后 `97 passed`、`EXIT=0`，`alembic_version=0001_create_companies`，`companies` 0 行、13 列 |

## 测试环境说明

- pytest 不使用内存 SQLite。`tests/conftest.py` 的会话级自动夹具读取 `CRM_DATABASE_URL`，通过 `SHOW server_version` / `SHOW server_version_num` 确认连接的是 PostgreSQL 16 后才执行 `alembic upgrade head`；未设置 URL、SQLite URL 或版本不符时直接以退出码 1 中止。
- 夹具为每个使用数据库的用例清空当前 schema 的 `companies` 表；测试结束（06）表内 0 行。
- `scripts/api_scenarios.py` 同样连接 `CRM_DATABASE_URL`、校验 PostgreSQL 16 并执行 Alembic 迁移，结束后清空自己创建的行。
- 测试实例是共用库，因此本次运行未在 `public` 建表，而是使用独立 schema `clawhunt_2808`，运行后已 `DROP SCHEMA ... CASCADE` 清理；库中其他 schema 未改动。
- 未设置 `CRM_DATABASE_URL` 时 `pytest` 的实测输出为 `! _pytest.outcomes.Exit: CRM_DATABASE_URL is required: the test suite runs on PostgreSQL 16 only. ... !`，退出码 1。
- `scripts/api_scenarios.py` 在 `CRM_DATABASE_URL` 缺失或后端不是 PostgreSQL 16 时打印错误并以退出码 2 结束。

## AC 对应

| AC | 证据 |
| --- | --- |
| 1. USCC ≥15 条参数化用例 | `02-collect.log` 中 `test_uscc_parameterized[...]` 共 18 条；`01-pytest.log` / `05-pg16-migrate-pytest.log` 在 PG16 上 97 条全通过；`03-ac-scenarios.log` 展示校验位错误与非法字符均 422 `CRM_USCC_INVALID` |
| 2. 名称 ≥10 条用例 | `02-collect.log` 中 `test_name_normalization_parameterized[...]` 共 14 条；`03-ac-scenarios.log` 在 PG16 上展示全角、括号、连续空格规范化结果 |
| 3. 8 条合法 + ≥6 条非法流转 | `test_lifecycle.py` 的合法边循环覆盖 8 条，非法边参数化 7 条，均在 PG16 上通过；`03-ac-scenarios.log` 在 PG16 上展示 409 与 `details.allowed` |
| 4. 转入 churned 缺 reason 返回 422 | `REASON_CASES` 含缺省、空白、1 字、2 字、200 字、201 字，均在 PG16 上通过；`03-ac-scenarios.log` 在 PG16 上展示 422 `CRM_LIFECYCLE_REASON_REQUIRED` |
