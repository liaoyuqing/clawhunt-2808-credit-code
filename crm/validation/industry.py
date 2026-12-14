"""GB/T 4754-2017 gate/major-class validation backed by a bundled JSON file."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from crm.errors import ApiError

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "industry_gbt4754.json"
STANDARD = "GB/T 4754-2017"


@lru_cache(maxsize=1)
def load_dictionary() -> dict:
    with DATA_FILE.open(encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def _index() -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    data = load_dictionary()
    categories = {gate: tuple(majors) for gate, majors in data["categories"].items()}
    major_to_gate = {
        major: gate for gate, majors in categories.items() for major in majors
    }
    return categories, major_to_gate


def category_count() -> int:
    return len(_index()[0])


def major_count() -> int:
    return len(_index()[1])


def normalize_industry_code(raw: str | None) -> str:
    """Validate a gate letter, a 2-digit major class, or a longer GB/T code.

    Accepted shapes:
    - one gate letter A-T (for example ``I``);
    - a two digit major class (for example ``65``);
    - gate + major class (for example ``I65``);
    - a four digit small-class style code whose first two digits are a known
      major class (for example ``6513``). Validation happens at major-class
      granularity because the bundled dictionary stores gates and majors.
    """
    if not isinstance(raw, str):
        raise _invalid(raw, "行业代码必须是字符串")
    code = raw.strip().upper()
    categories, major_to_gate = _index()

    valid = False
    if len(code) == 1:
        valid = code in categories
    elif len(code) == 2:
        valid = code in major_to_gate
    elif len(code) == 3:
        valid = code[0] in categories and code[1:] in categories[code[0]]
    elif len(code) == 4:
        valid = code[:2] in major_to_gate

    if not valid:
        raise _invalid(raw, "行业代码不在 GB/T 4754-2017 门类/大类字典中")
    return code


def _invalid(raw: object, message: str) -> ApiError:
    return ApiError(
        422,
        "CRM_INDUSTRY_INVALID",
        message,
        {"value": raw if isinstance(raw, str) else None, "standard": STANDARD},
    )
