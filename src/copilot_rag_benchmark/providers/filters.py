"""Translate the benchmark's canonical metadata filters into provider filters.

Providers must fail closed for filters they cannot express. Silently dropping a
filter would make two providers answer different questions while appearing
comparable.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from ..errors import InvalidFilterError

_COPILOT_FIELDS = {
    "path": ("Path", "string"),
    "file_extension": ("FileExtension", "string"),
    "filename": ("Filename", "string"),
    "file_type": ("FileType", "string"),
    "title": ("Title", "string"),
    "author": ("Author", "string"),
    "site_id": ("SiteID", "string"),
    "modified_by": ("ModifiedBy", "string"),
    "information_protection_label_id": ("InformationProtectionLabelId", "string"),
    "last_modified_time": ("LastModifiedTime", "date"),
}
_GRAPH_FIELDS = {
    "path": "Path",
    "file_extension": "FileExtension",
    "filename": "Filename",
    "file_type": "FileType",
    "title": "Title",
    "author": "Author",
    "last_modified_time": "LastModifiedTime",
}
_SAFE_KQL_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,127}$")
_SAFE_KQL_STRING = re.compile(r'^[^"\\\r\n]{1,512}$')


def _validate_kql_string(value: Any, *, field: str) -> str:
    if not isinstance(value, (str, int, float)):
        raise InvalidFilterError(f"Filter '{field}' requires a scalar value")
    text = str(value)
    if not _SAFE_KQL_STRING.match(text):
        raise InvalidFilterError(
            f"Filter '{field}' contains quotes, backslashes, newlines, or exceeds 512 characters; "
            "refusing to build KQL from ambiguous input"
        )
    return text


def _validate_date(value: Any, *, field: str) -> str:
    text = str(value)
    try:
        parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise InvalidFilterError(f"Filter '{field}' requires an ISO date (YYYY-MM-DD)") from exc
    return parsed.isoformat()


def _kql_expressions(
    filters: dict[str, Any],
    *,
    fields: dict[str, str],
    date_fields: set[str] = frozenset({"last_modified_time"}),
) -> str:
    if not isinstance(filters, dict) or not filters:
        raise InvalidFilterError("filters must be a non-empty object")
    expressions: list[str] = []
    for key, value in filters.items():
        if key.endswith("__gte") or key.endswith("__lte"):
            base, operator = key.rsplit("__", 1)
            if base not in date_fields or base not in fields:
                raise InvalidFilterError(f"Filter operator '{key}' is not supported by the Microsoft adapter")
            kql_field = fields[base]
            date_value = _validate_date(value, field=key)
            comparator = ">=" if operator == "gte" else "<="
            expressions.append(f"{kql_field}{comparator}{date_value}")
            continue
        if key not in fields:
            raise InvalidFilterError(
                f"Filter field '{key}' has no documented Microsoft KQL mapping in this adapter; "
                "the request is refused rather than run unfiltered"
            )
        kql_field = fields[key]
        values = value if isinstance(value, list) else [value]
        if not values or len(values) > 20:
            raise InvalidFilterError(f"Filter '{key}' must contain 1–20 values")
        converted = []
        for item in values:
            if key in date_fields:
                converted.append(_validate_date(item, field=key))
            else:
                converted.append(_validate_kql_string(item, field=key))
        if key in date_fields:
            # Date equality is unsupported; callers must use __gte/__lte.
            raise InvalidFilterError(f"Date filter '{key}' must use __gte or __lte")
        if len(converted) == 1:
            expressions.append(f'{kql_field}:"{converted[0]}"')
        else:
            expressions.append("(" + " OR ".join(f'{kql_field}:"{value}"' for value in converted) + ")")
    return " AND ".join(expressions)


def build_copilot_filter(filters: dict[str, Any], *, data_source: str = "sharePoint") -> str:
    if data_source == "externalItem":
        raise InvalidFilterError(
            "Copilot Retrieval filters for dataSource='externalItem' are not implemented: connector "
            "queryable fields are deployment-specific and invalid KQL can run unfiltered. Refusing the "
            "request instead of compiling an unverified SharePoint schema against connector data."
        )
    if data_source not in {"sharePoint", "oneDriveBusiness"}:
        raise InvalidFilterError(f"Unsupported Copilot Retrieval dataSource for filters: {data_source!r}")
    fields = {key: value[0] for key, value in _COPILOT_FIELDS.items()}
    return _kql_expressions(filters, fields=fields)


def build_graph_kql_filter(filters: dict[str, Any]) -> str:
    return _kql_expressions(filters, fields=_GRAPH_FIELDS)


def matches_local_filters(metadata: dict[str, Any], filters: dict[str, Any]) -> bool:
    """Evaluate canonical equality/comparison filters against local document metadata.

    Supported forms:
      {"department": "Finance"}
      {"department": ["Finance", "Legal"]}
      {"year__gte": 2024, "year__lte": 2026}
      {"tags__contains": "security"}
      {"title__prefix": "Accessibility"}
    Nested metadata is addressed with dotted keys such as "owner.department".
    """

    if not filters:
        return True
    if not isinstance(filters, dict):
        raise InvalidFilterError("filters must be an object")
    for raw_key, expected in filters.items():
        if not isinstance(raw_key, str) or not raw_key:
            raise InvalidFilterError("filter keys must be non-empty strings")
        operator = "eq"
        key = raw_key
        for candidate in ("__gte", "__lte", "__gt", "__lt", "__in", "__contains", "__prefix", "__eq"):
            if raw_key.endswith(candidate):
                operator = candidate[2:]
                key = raw_key[: -len(candidate)]
                break
        actual: Any = metadata
        for part in key.split("."):
            if not isinstance(actual, dict) or part not in actual:
                actual = _MISSING
                break
            actual = actual[part]
        if actual is _MISSING:
            return False
        if operator == "eq":
            if isinstance(expected, list):
                if actual not in expected:
                    return False
            elif actual != expected:
                return False
        elif operator == "in":
            if not isinstance(expected, list) or actual not in expected:
                return False
        elif operator in {"gte", "lte", "gt", "lt"}:
            try:
                if operator == "gte" and not actual >= expected:
                    return False
                if operator == "lte" and not actual <= expected:
                    return False
                if operator == "gt" and not actual > expected:
                    return False
                if operator == "lt" and not actual < expected:
                    return False
            except TypeError:
                return False
        elif operator == "contains":
            try:
                if expected not in actual:
                    return False
            except TypeError:
                return False
        elif operator == "prefix" and (
            not isinstance(actual, str) or not actual.lower().startswith(str(expected).lower())
        ):
            return False
    return True


_MISSING = object()


def validate_local_filters(filters: dict[str, Any]) -> None:
    """Validate filter syntax before a local benchmark starts."""

    if not isinstance(filters, dict):
        raise InvalidFilterError("filters must be an object")
    allowed = {"eq", "in", "gte", "lte", "gt", "lt", "contains", "prefix"}
    for raw_key, value in filters.items():
        if not isinstance(raw_key, str) or not raw_key:
            raise InvalidFilterError("filter keys must be non-empty strings")
        parts = raw_key.split("__")
        if len(parts) > 2 or (len(parts) == 2 and parts[1] not in allowed):
            raise InvalidFilterError(f"Unsupported local filter operator in '{raw_key}'")
        if not parts[0] or any(not segment for segment in parts[0].split(".")):
            raise InvalidFilterError(f"Invalid local filter field '{raw_key}'")
        if parts[-1] in {"gte", "lte", "gt", "lt"} and not isinstance(value, (int, float, str)):
            raise InvalidFilterError(f"Comparison filter '{raw_key}' requires a scalar value")
