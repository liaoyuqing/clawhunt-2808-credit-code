"""Unified Social Credit Code (GB 32100-2015) normalization and checksum."""

from __future__ import annotations

import re

from crm.errors import ApiError

USCC_LENGTH = 18
USCC_CHARSET = "0123456789ABCDEFGHJKLMNPQRTUWXY"
USCC_WEIGHTS = (1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28)
USCC_INDEX = {char: index for index, char in enumerate(USCC_CHARSET)}

_SEPARATORS = re.compile(r"[\s\-]+")


def normalize_uscc(raw: str | None) -> str:
    """Remove whitespace/hyphens, upper-case, and return 18 characters."""
    if not isinstance(raw, str):
        raise _invalid(raw, "统一社会信用代码必须是字符串")
    normalized = _SEPARATORS.sub("", raw).upper()
    if len(normalized) != USCC_LENGTH:
        raise _invalid(raw, "统一社会信用代码必须为 18 位")
    return normalized


def uscc_checksum(first_seventeen: str) -> str:
    """Return the GB 32100-2015 check character for the first 17 characters."""
    if len(first_seventeen) != 17:
        raise ValueError("first_seventeen must contain exactly 17 characters")
    total = 0
    for index, char in enumerate(first_seventeen):
        if char not in USCC_INDEX:
            raise ValueError(f"character {char!r} is outside the USCC charset")
        total += USCC_INDEX[char] * USCC_WEIGHTS[index]
    return USCC_CHARSET[(31 - total % 31) % 31]


def validate_uscc(raw: str | None) -> str:
    """Normalize and validate a USCC, raising 422 CRM_USCC_INVALID on failure."""
    code = normalize_uscc(raw)
    illegal = sorted({char for char in code if char not in USCC_INDEX})
    if illegal:
        raise _invalid(raw, "统一社会信用代码含非法字符", {"illegal_characters": illegal})
    expected = uscc_checksum(code[:17])
    if code[17] != expected:
        raise _invalid(
            raw, "统一社会信用代码校验位不匹配", {"expected_check_character": expected}
        )
    return code


def _invalid(
    raw: object, message: str, details: dict[str, object] | None = None
) -> ApiError:
    payload: dict[str, object] = {"value": raw if isinstance(raw, str) else None}
    if details:
        payload.update(details)
    return ApiError(422, "CRM_USCC_INVALID", message, payload)
