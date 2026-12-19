"""Map provider-specific identifiers to benchmark corpus document ids."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..models import Document

_URL_METADATA_KEYS = (
    "webUrl",
    "web_url",
    "url",
    "uri",
    "source_url",
    "sourceUrl",
    "weburl",
    "sourceUri",
)
_ID_METADATA_KEYS = (
    "resourceId",
    "resource_id",
    "itemId",
    "item_id",
    "driveItemId",
    "drive_item_id",
    "listItemId",
    "list_item_id",
    "externalId",
    "external_id",
)


def canonicalize_url(value: str) -> str | None:
    """Normalize an HTTP(S) URL without altering case-sensitive path/query ids."""

    candidate = value.strip()
    if not candidate:
        return None
    try:
        parts = urlsplit(candidate)
    except ValueError:
        return None
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return None
    query_pairs = [
        (key, val)
        for key, val in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
    ]
    # Decoding and re-encoding stabilizes harmless percent-encoding differences
    # while preserving the order and case of meaningful parameters.
    query = urlencode(query_pairs, doseq=True)
    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path or "/",
            query,
            "",
        )
    ).rstrip("/")


@dataclass(frozen=True)
class Resolution:
    document_id: str
    method: str


class DocumentResolver:
    """Resolve hits by exact corpus id, normalized URL, or declared identifiers."""

    def __init__(self, documents: Iterable[Document]) -> None:
        self._ids: dict[str, str] = {}
        # None is an explicit ambiguity marker: two corpus documents share the
        # same canonical URL, so a URL-only hit must not be guessed onto one.
        self._urls: dict[str, str | None] = {}
        self._identifiers: dict[str, set[str]] = {}
        for document in documents:
            self._add(document)

    def _register_url(self, canonical: str, document_id: str) -> None:
        if canonical not in self._urls:
            self._urls[canonical] = document_id
        elif self._urls[canonical] != document_id:
            self._urls[canonical] = None

    def _add(self, document: Document) -> None:
        self._ids[document.id] = document.id
        for candidate in (document.uri, *document.identifiers.values()):
            if not candidate:
                continue
            canonical = canonicalize_url(str(candidate))
            if canonical:
                self._register_url(canonical, document.id)
            else:
                key = str(candidate).strip()
                if key:
                    self._identifiers.setdefault(key, set()).add(document.id)
        for key, value in document.identifiers.items():
            self._identifiers.setdefault(str(value), set()).add(document.id)
            self._identifiers.setdefault(f"{key}:{value}", set()).add(document.id)
        for key in ("webUrl", "id", "resourceId", "driveId", "itemId"):
            value = document.metadata.get(key)
            if isinstance(value, str) and value.strip():
                clean = value.strip()
                canonical = canonicalize_url(clean) if key == "webUrl" else None
                if canonical:
                    # Metadata-declared URLs participate in the same
                    # canonical/ambiguous URL map as document.uri.
                    self._register_url(canonical, document.id)
                else:
                    self._identifiers.setdefault(clean, set()).add(document.id)

    def identifiers_for_document(self, document_id: str) -> set[str]:
        return {key for key, owners in self._identifiers.items() if owners == {document_id}}

    def resolve(self, *, candidates: Iterable[Any] = ()) -> Resolution | None:
        """Try candidate ids/URLs in order and return an unambiguous mapping."""

        for raw in candidates:
            if raw is None:
                continue
            value = str(raw).strip()
            if not value:
                continue
            if value in self._ids:
                return Resolution(self._ids[value], "document_id")
            canonical = canonicalize_url(value)
            if canonical and canonical in self._urls:
                owner = self._urls[canonical]
                if owner is not None:
                    return Resolution(owner, "url")
                # This URL maps to multiple corpus documents. Do not guess one,
                # but still let a later explicit unique id resolve the hit.
                continue
            owners = self._identifiers.get(value)
            if owners and len(owners) == 1:
                return Resolution(next(iter(owners)), "identifier")
        return None

    def resolve_metadata(self, metadata: dict[str, Any] | None) -> Resolution | None:
        if not isinstance(metadata, dict):
            return None
        candidates: list[Any] = []
        for key in (*_URL_METADATA_KEYS, *_ID_METADATA_KEYS):
            value = metadata.get(key)
            if isinstance(value, (str, int)):
                candidates.append(value)
        direct = self.resolve(candidates=candidates)
        if direct is not None:
            return direct
        # Nested resourceMetadata facets can carry document URLs/ids.
        for value in metadata.values():
            if isinstance(value, dict):
                nested = self.resolve_metadata(value)
                if nested is not None:
                    return nested
        return None
