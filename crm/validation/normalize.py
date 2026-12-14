"""Company name normalization shared by company, lead and contract callers."""

from __future__ import annotations

import re
import unicodedata

from crm.errors import ApiError

NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 200

_WHITESPACE = re.compile(r"\s+")
_BRACKETS = str.maketrans({"(": "（", ")": "）"})


def normalize_company_name(raw: str | None) -> str:
    """Normalize a company name and enforce the 2-200 character rule.

    The pipeline is: NFKC width folding, bracket unification, whitespace
    collapsing and finally trimming. It is a pure function: the same input
    always yields the same output and no database access happens here.
    """
    if not isinstance(raw, str):
        raise ApiError(
            422,
            "CRM_NAME_INVALID",
            "企业名称必须是字符串",
            {"min_length": NAME_MIN_LENGTH, "max_length": NAME_MAX_LENGTH},
        )

    text = unicodedata.normalize("NFKC", raw)
    text = text.translate(_BRACKETS)
    text = _WHITESPACE.sub(" ", text).strip()

    if not NAME_MIN_LENGTH <= len(text) <= NAME_MAX_LENGTH:
        raise ApiError(
            422,
            "CRM_NAME_INVALID",
            "企业名称规范化后长度必须为 2-200 个字符",
            {
                "normalized_length": len(text),
                "min_length": NAME_MIN_LENGTH,
                "max_length": NAME_MAX_LENGTH,
            },
        )
    return text
