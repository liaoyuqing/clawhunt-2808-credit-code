"""Parameterized tests for name normalization, USCC and industry validation."""

from __future__ import annotations

import pytest

from crm.errors import ApiError
from crm.validation.industry import category_count, major_count, normalize_industry_code
from crm.validation.normalize import normalize_company_name
from crm.validation.uscc import (
    USCC_CHARSET,
    USCC_WEIGHTS,
    normalize_uscc,
    uscc_checksum,
    validate_uscc,
)

# (raw input, expected normalized code or None for invalid, case id)
USCC_CASES: list[tuple[str, str | None, str]] = [
    ("91350100M000100Y43", "91350100M000100Y43", "valid_standard"),
    ("91330106MA2K00001K", "91330106MA2K00001K", "valid_software_company"),
    ("91110108MA01ABCDEN", "91110108MA01ABCDEN", "valid_beijing_prefix"),
    ("91530100MA6K0000XR", "91530100MA6K0000XR", "valid_kunming_prefix"),
    (" 91350100m000100y43 ", "91350100M000100Y43", "lowercase_and_spaces"),
    ("91350100-M000100Y4-3", "91350100M000100Y43", "hyphens_removed"),
    ("91350100M000100Y44", None, "wrong_check_digit"),
    ("91350100M000100I43", None, "contains_letter_i"),
    ("91350100M000100O43", None, "contains_letter_o"),
    ("91350100M000100Z43", None, "contains_letter_z"),
    ("91350100M000100S43", None, "contains_letter_s"),
    ("91350100M000100V43", None, "contains_letter_v"),
    ("91350100M000100Y4", None, "length_17"),
    ("91350100M000100Y433", None, "length_19"),
    ("", None, "empty_string"),
    ("   ", None, "only_spaces"),
    ("91350100M000100Y4*", None, "symbol_outside_charset"),
    ("９１３５０１００Ｍ０００１００Ｙ４３", None, "fullwidth_digits"),
]

NAME_CASES: list[tuple[str, str, str]] = [
    ("ＡＢＣ公司", "ABC公司", "fullwidth_letters"),
    ("某某(北京)公司", "某某（北京）公司", "english_brackets"),
    ("  某某公司  ", "某某公司", "leading_trailing_spaces"),
    ("某某   科技", "某某 科技", "repeated_spaces"),
    ("某某\u3000\u3000科技", "某某 科技", "ideographic_spaces"),
    ("１２３４５", "12345", "fullwidth_digits"),
    ("  ＡＢＣ  （北京）  ", "ABC （北京）", "mixed_width_and_spaces"),
    ("某某\t\n科技", "某某 科技", "tabs_and_newlines"),
    ("a(b)c", "a（b）c", "ascii_brackets_latin"),
    ("某某（北京）公司", "某某（北京）公司", "chinese_brackets_stay"),
    ("Ａ－Ｂ", "A-B", "fullwidth_hyphen"),
    ("①号公司", "1号公司", "circled_digit_folds"),
    ("某某（北京）  科技", "某某（北京） 科技", "bracket_then_spaces"),
    ("  甲乙  ", "甲乙", "two_character_boundary"),
]


@pytest.mark.parametrize(
    ("raw", "expected", "case_id"), USCC_CASES, ids=[case[2] for case in USCC_CASES]
)
def test_uscc_parameterized(raw: str, expected: str | None, case_id: str) -> None:
    if expected is None:
        with pytest.raises(ApiError) as excinfo:
            validate_uscc(raw)
        assert excinfo.value.status_code == 422
        assert excinfo.value.code == "CRM_USCC_INVALID"
    else:
        assert validate_uscc(raw) == expected


def test_uscc_case_count_is_at_least_fifteen() -> None:
    assert len(USCC_CASES) >= 15


def test_uscc_charset_excludes_ambiguous_letters() -> None:
    assert len(USCC_CHARSET) == 31
    for letter in "IOZSV":
        assert letter not in USCC_CHARSET


def test_uscc_weights_match_standard() -> None:
    assert USCC_WEIGHTS == (1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28)
    assert uscc_checksum("91350100M000100Y4") == "3"
    assert uscc_checksum("91330106MA2K00001") == "K"


def test_uscc_checksum_rejects_bad_input() -> None:
    with pytest.raises(ValueError):
        uscc_checksum("91350100M000100Y")
    with pytest.raises(ValueError):
        uscc_checksum("91350100M000100I4")


def test_normalize_uscc_only_strips_and_uppercases() -> None:
    assert normalize_uscc(" 91350100-m000100y4-3 ") == "91350100M000100Y43"


@pytest.mark.parametrize(
    ("raw", "expected", "case_id"), NAME_CASES, ids=[case[2] for case in NAME_CASES]
)
def test_name_normalization_parameterized(raw: str, expected: str, case_id: str) -> None:
    assert normalize_company_name(raw) == expected


def test_name_case_count_is_at_least_ten() -> None:
    assert len(NAME_CASES) >= 10


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "A", "A" * 201, None],
    ids=["empty", "spaces_only", "one_char", "length_201", "none"],
)
def test_name_rejects_invalid_length(raw) -> None:
    with pytest.raises(ApiError) as excinfo:
        normalize_company_name(raw)
    assert excinfo.value.status_code == 422
    assert excinfo.value.code == "CRM_NAME_INVALID"


def test_name_accepts_two_and_two_hundred_characters() -> None:
    assert normalize_company_name("甲乙") == "甲乙"
    assert normalize_company_name("甲" * 200) == "甲" * 200


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("A", "A"),
        ("a", "A"),
        ("05", "05"),
        ("65", "65"),
        ("I65", "I65"),
        ("i65", "I65"),
        ("6513", "6513"),
        ("97", "97"),
        ("t", "T"),
    ],
    ids=[
        "gate_letter",
        "gate_lowercase",
        "major_agriculture",
        "major_software",
        "gate_plus_major",
        "gate_plus_major_lowercase",
        "four_digit_small_class",
        "major_international",
        "gate_t_lowercase",
    ],
)
def test_industry_accepts_known_codes(raw: str, expected: str) -> None:
    assert normalize_industry_code(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "U", "98", "99", "Z", "ABC", "I66", "0000", "6A", None],
    ids=[
        "empty",
        "gate_beyond_t",
        "major_98",
        "major_99",
        "gate_z",
        "three_letters",
        "wrong_gate_major_pair",
        "zero_major",
        "mixed",
        "none",
    ],
)
def test_industry_rejects_unknown_codes(raw) -> None:
    with pytest.raises(ApiError) as excinfo:
        normalize_industry_code(raw)
    assert excinfo.value.status_code == 422
    assert excinfo.value.code == "CRM_INDUSTRY_INVALID"


def test_industry_dictionary_shape() -> None:
    from crm.validation.industry import load_dictionary

    data = load_dictionary()
    assert data["standard"] == "GB/T 4754-2017"
    assert category_count() == 20
    assert set(data["categories"]) == set("ABCDEFGHIJKLMNOPQRST")
    assert major_count() == 97
    assert len(data["major_names"]) == 97


def test_industry_inner_space_is_not_valid() -> None:
    with pytest.raises(ApiError):
        normalize_industry_code("I 65")
