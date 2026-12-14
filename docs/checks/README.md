# 证据日志

本目录存放真实命令输出，供审查者逐条复核。生成环境：Windows、PowerShell、Python 3.11.9、pytest 9.2.0。日志为 UTF-8 文本，命令与退出码均写在文件内。

| 文件 | 生成命令 | 关键结果 |
| --- | --- | --- |
| `01-pytest.log` | `python -m pytest --no-header -q -p no:asyncio` | `97 passed`，`EXIT=0` |
| `02-collect.log` | `python -m pytest --collect-only -q --no-header -p no:asyncio -p no:randomly` | 97 条用例及参数化 id |
| `03-ac-scenarios.log` | `python scripts/api_scenarios.py` | 四条 AC 的实际状态码与错误码 |
| `04-postgres-ddl.log` | `CRM_DATABASE_URL=postgresql+psycopg:// python -m alembic upgrade head --sql` | PostgreSQL 16 方言的建表 DDL |

## AC 对应

| AC | 证据 |
| --- | --- |
| 1. USCC ≥15 条参数化用例 | `02-collect.log` 中 `test_uscc_parameterized[...]` 共 18 条；`01-pytest.log` 全部通过；`03-ac-scenarios.log` 展示校验位错误与非法字符均 422 `CRM_USCC_INVALID` |
| 2. 名称 ≥10 条用例 | `02-collect.log` 中 `test_name_normalization_parameterized[...]` 共 14 条；`03-ac-scenarios.log` 展示全角、括号、连续空格规范化结果 |
| 3. 8 条合法 + ≥6 条非法流转 | `test_lifecycle.py` 的合法边循环覆盖 8 条，非法边参数化 7 条；`03-ac-scenarios.log` 展示 409 与 `details.allowed` |
| 4. 转入 churned 缺 reason 返回 422 | `REASON_CASES` 含缺省、空白、1 字、2 字、200 字、201 字；`03-ac-scenarios.log` 展示 422 `CRM_LIFECYCLE_REASON_REQUIRED` |
