"""Canonical filters: fail-closed Microsoft KQL generation and local evaluation."""

from __future__ import annotations

import pytest

from copilot_rag_benchmark.errors import InvalidFilterError
from copilot_rag_benchmark.providers.filters import (
    build_copilot_filter,
    build_graph_kql_filter,
    matches_local_filters,
    validate_local_filters,
)


def test_copilot_filter_builds_allowlisted_kql() -> None:
    expression = build_copilot_filter(
        {
            "title": ["Expense policy", "Travel guide"],
            "file_extension": "md",
            "last_modified_time__gte": "2025-01-02",
            "last_modified_time__lte": "2025-12-31",
        }
    )
    assert expression == (
        '(Title:"Expense policy" OR Title:"Travel guide") AND FileExtension:"md" '
        "AND LastModifiedTime>=2025-01-02 AND LastModifiedTime<=2025-12-31"
    )
    assert build_copilot_filter({"site_id": "site-123"}) == 'SiteID:"site-123"'
    assert build_copilot_filter({"information_protection_label_id": "label-7"}) == 'InformationProtectionLabelId:"label-7"'


def test_graph_filter_is_restricted_to_documented_fields() -> None:
    assert build_graph_kql_filter({"author": "Alice", "path": "/sites/policy"}) == (
        'Author:"Alice" AND Path:"/sites/policy"'
    )
    with pytest.raises(InvalidFilterError, match="no documented Microsoft KQL mapping"):
        build_graph_kql_filter({"site_id": "site-123"})
    with pytest.raises(InvalidFilterError, match="no documented Microsoft KQL mapping"):
        build_graph_kql_filter({"information_protection_label_id": "label-7"})


@pytest.mark.parametrize(
    "bad_filter",
    [
        {"title": 'policy" OR "secret'},
        {"title": "policy\\other"},
        {"title": "line1\nline2"},
        {"title": ""},
        {"title": "x" * 513},
        {"title": ["ok", "bad\nvalue"]},
        {"title": []},
        {"title": [f"value-{index}" for index in range(21)]},
        {"title": {"nested": "object"}},
        {"author": None},
    ],
)
def test_kql_injection_and_ambiguous_input_is_rejected(bad_filter: dict) -> None:
    with pytest.raises(InvalidFilterError):
        build_copilot_filter(bad_filter)
    with pytest.raises(InvalidFilterError):
        build_graph_kql_filter(bad_filter)


def test_dates_must_be_iso_and_cannot_use_equality() -> None:
    with pytest.raises(InvalidFilterError, match="ISO date"):
        build_copilot_filter({"last_modified_time__gte": "yesterday"})
    with pytest.raises(InvalidFilterError, match="must use __gte or __lte"):
        build_copilot_filter({"last_modified_time": "2025-01-01"})
    with pytest.raises(InvalidFilterError, match="not supported"):
        build_copilot_filter({"title__gte": "A"})
    with pytest.raises(InvalidFilterError, match="non-empty object"):
        build_copilot_filter({})
    with pytest.raises(InvalidFilterError, match="1–20 values"):
        build_copilot_filter({"title": []})


def test_local_filters_support_equality_lists_comparisons_contains_prefix_and_nested() -> None:
    metadata = {
        "department": "Finance",
        "year": 2024,
        "tags": ["expense", "policy"],
        "title": "Expense Policy",
        "owner": {"department": "Finance"},
    }
    assert matches_local_filters(metadata, {}) is True
    assert matches_local_filters(metadata, {"department": "Finance"}) is True
    assert matches_local_filters(metadata, {"department": ["Legal", "Finance"]}) is True
    assert matches_local_filters(metadata, {"department": "Legal"}) is False
    assert matches_local_filters(metadata, {"year__gte": 2024, "year__lte": 2025}) is True
    assert matches_local_filters(metadata, {"year__gt": 2024}) is False
    assert matches_local_filters(metadata, {"year__lt": 2024}) is False
    assert matches_local_filters(metadata, {"tags__contains": "policy"}) is True
    assert matches_local_filters(metadata, {"tags__contains": "travel"}) is False
    assert matches_local_filters(metadata, {"title__prefix": "expense"}) is True
    assert matches_local_filters(metadata, {"owner.department": "Finance"}) is True
    assert matches_local_filters(metadata, {"owner.missing": "Finance"}) is False


def test_local_filters_fail_closed_on_type_mismatch_and_unknown_operator() -> None:
    assert matches_local_filters({"year": 2024}, {"year__gte": "not-a-number"}) is False
    assert matches_local_filters({"title": None}, {"title__prefix": "Ex"}) is False
    validate_local_filters({"owner.department": "Finance", "year__gte": 2020})
    for bad in (
        {"department__regex": ".*"},
        {"": "x"},
        {"owner..department": "Finance"},
        {"year__gte": ["2020"]},
        {"a__b__c": 1},
        "not-a-dict",
        {"": 1},
    ):
        with pytest.raises(InvalidFilterError):
            validate_local_filters(bad)  # type: ignore[arg-type]


def test_copilot_external_item_filters_fail_closed() -> None:
    with pytest.raises(InvalidFilterError, match="externalItem"):
        build_copilot_filter({"title": "Policy"}, data_source="externalItem")
