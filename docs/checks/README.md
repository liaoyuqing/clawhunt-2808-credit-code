# 证据日志

本目录存放真实命令输出，供审查者逐条复核。生成环境：Windows、PowerShell、Python 3.11.9、pytest 9.2.0、Docker Compose v5.8.1。测试数据库为仓库 `docker-compose.yml` 启动的一次性容器（镜像 `pgvector/pgvector:pg16`，宿主端口 25460，库 `crm_test`、角色 `crm`、无口令、仅回环地址）；容器内 `SELECT version()` 实测为 `PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1)`。日志为 UTF-8 文本，命令与退出码均写在文件内。

| 文件 | 生成命令 | 关键结果 |
| --- | --- | --- |
| `01-pytest.log` | 新起空 PG16 容器后直接执行 `python -m pytest --no-header -q -p no:asyncio`（不手工迁移，由夹具迁移） | `97 passed`，`EXIT=0` |
| `02-collect.log` | `python -m pytest --collect-only -q --no-header -p no:asyncio -p no:randomly` | 97 条用例及参数化 id（仅收集，不连库） |
| `03-ac-scenarios.log` | 在 PG16 容器上执行 `python scripts/api_scenarios.py` | 首行 `DB: PostgreSQL 16.16 ... (backend=postgresql)`，四条 AC 的实际状态码与错误码 |
| `04-postgres-ddl.log` | `CRM_DATABASE_URL=postgresql+psycopg:// python -m alembic upgrade head --sql` | PostgreSQL 方言离线 DDL（保留作对照，不作为运行证据） |
| `05-pg16-selftest.log` | `python scripts/selftest_pg16.py` | compose 启动、`PostgreSQL 16.16`、`alembic upgrade head` 执行 `0001_create_companies`、`alembic current` 为 head、`97 passed`、`EXIT=0`、容器与卷已清理 |
| `06-pg16-fixture.log` | 空 PG16 容器上 `docker compose exec -T db psql ...` 查询 → `python -m pytest --no-header -q -p no:asyncio` → 再次查询 | 迁移前 `companies` 与 `alembic_version` 均为 ABSENT；夹具自动迁移后 `97 passed`、`EXIT=0`，`alembic_version=0001_create_companies`，`companies` 0 行、13 列 |

## 测试环境说明

- pytest 不再使用内存 SQLite。`tests/conftest.py` 的会话级自动夹具读取 `CRM_DATABASE_URL`，通过 `SHOW server_version` / `SHOW server_version_num` 确认连接的是 PostgreSQL 16 后才执行 `alembic upgrade head`；未设置 URL、SQLite URL 或版本不符时直接以退出码 1 中止。
- 夹具为每个使用数据库的用例清空 `companies` 表；测试结束（06）表内 0 行，容器由 `docker compose down -v` 销毁。
- `scripts/api_scenarios.py` 同样连接 `CRM_DATABASE_URL`、校验 PostgreSQL 16 并执行 Alembic 迁移，结束后清空自己创建的行。
- 未设置 `CRM_DATABASE_URL` 时 `pytest` 的实测输出为 `! _pytest.outcomes.Exit: CRM_DATABASE_URL is required: the test suite runs on PostgreSQL 16 only. ... !`，退出码 1。

## AC 对应

| AC | 证据 |
| --- | --- |
| 1. USCC ≥15 条参数化用例 | `02-collect.log` 中 `test_uscc_parameterized[...]` 共 18 条；`01-pytest.log` / `05-pg16-selftest.log` 在 PG16 上 97 条全通过；`03-ac-scenarios.log` 展示校验位错误与非法字符均 422 `CRM_USCC_INVALID` |
| 2. 名称 ≥10 条用例 | `02-collect.log` 中 `test_name_normalization_parameterized[...]` 共 14 条；`03-ac-scenarios.log` 在 PG16 上展示全角、括号、连续空格规范化结果 |
| 3. 8 条合法 + ≥6 条非法流转 | `test_lifecycle.py` 的合法边循环覆盖 8 条，非法边参数化 7 条，均在 PG16 上通过；`03-ac-scenarios.log` 在 PG16 上展示 409 与 `details.allowed` |
| 4. 转入 churned 缺 reason 返回 422 | `REASON_CASES` 含缺省、空白、1 字、2 字、200 字、201 字，均在 PG16 上通过；`03-ac-scenarios.log` 在 PG16 上展示 422 `CRM_LIFECYCLE_REASON_REQUIRED` |
