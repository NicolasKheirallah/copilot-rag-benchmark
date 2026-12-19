"""Dataset contracts, validation, storage, and portable import/export."""

from __future__ import annotations

import csv
import json
import math
import re
import shutil
import tempfile
import threading
import uuid
from collections import Counter
from collections.abc import Iterable
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from .errors import ConflictError, DatasetValidationError, NotFoundError
from .models import (
    AccessContext,
    DatasetBundle,
    DatasetManifest,
    Document,
    Query,
    RelevanceJudgment,
    SupportingEvidence,
)
from .util import canonical_json, sha256_text
from .workspace import Workspace

DatasetFormat = Literal["json", "jsonl", "beir", "csv", "parquet"]
_SAFE_DATASET_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
try:  # POSIX advisory lock; also works across threads with separate descriptors.
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback below
    fcntl = None  # type: ignore[assignment]
try:  # Windows advisory lock fallback.
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None  # type: ignore[assignment]
_PROCESS_LOCK_GUARD = threading.Lock()
_PROCESS_LOCKS: dict[str, threading.RLock] = {}


@contextmanager
def _dataset_lock(path: Path, *, exclusive: bool) -> Iterable[None]:
    """Serialize dataset replacement with readers across threads/processes."""

    path.parent.mkdir(parents=True, exist_ok=True)
    key = str(path.resolve())
    with _PROCESS_LOCK_GUARD:
        process_lock = _PROCESS_LOCKS.setdefault(key, threading.RLock())
    with process_lock, path.open("a+", encoding="utf-8") as handle:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        elif msvcrt is not None:  # pragma: no cover - Windows
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            elif msvcrt is not None:  # pragma: no cover - Windows
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


class ValidationIssue(BaseModel):
    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    record_id: str | None = None


class ValidationReport(BaseModel):
    valid: bool
    issue_counts: dict[str, int] = Field(default_factory=dict)
    issues: list[ValidationIssue] = Field(default_factory=list)


def content_sha256(bundle: DatasetBundle) -> str:
    payload = {
        "documents": [item.model_dump(mode="json") for item in bundle.documents],
        "queries": [item.model_dump(mode="json") for item in bundle.queries],
        "judgments": [item.model_dump(mode="json") for item in bundle.judgments],
    }
    return sha256_text(canonical_json(payload))


def dataset_manifest_sha256(bundle: DatasetBundle) -> str:
    """Digest provenance-bearing manifest metadata (synthetic flag, source, licence)."""

    # content_sha256 covers records and languages is derived on store; neither
    # is provenance metadata, and both may be filled in by DatasetStore.save.
    payload = bundle.manifest.model_dump(mode="json", exclude={"content_sha256", "languages"})
    return sha256_text(canonical_json(payload))


def normalized_languages(bundle: DatasetBundle) -> list[str]:
    languages = {doc.language for doc in bundle.documents} | {query.language for query in bundle.queries}
    return sorted(languages)


def _document_allows(document: Document, access: AccessContext) -> bool:
    if document.allowed_principals is None:
        return True
    principals = {access.principal, *access.groups}
    return bool(principals & set(document.allowed_principals))


def validate_bundle(bundle: DatasetBundle) -> ValidationReport:
    issues: list[ValidationIssue] = []

    def add(severity: Literal["error", "warning", "info"], code: str, message: str, record_id: str | None = None) -> None:
        issues.append(ValidationIssue(severity=severity, code=code, message=message, record_id=record_id))

    document_counts = Counter(document.id for document in bundle.documents)
    for document_id, count in document_counts.items():
        if count > 1:
            add("error", "DUPLICATE_DOCUMENT_ID", f"Document id '{document_id}' appears {count} times.", document_id)
    query_counts = Counter(query.id for query in bundle.queries)
    for query_id, count in query_counts.items():
        if count > 1:
            add("error", "DUPLICATE_QUERY_ID", f"Query id '{query_id}' appears {count} times.", query_id)

    documents = {document.id: document for document in bundle.documents}
    queries = {query.id: query for query in bundle.queries}
    for document in bundle.documents:
        if not document.text.strip():
            add("error", "EMPTY_DOCUMENT_TEXT", "Document text is empty or whitespace.", document.id)
        if document.title and len(document.title) > 500:
            add("warning", "LONG_DOCUMENT_TITLE", "Document title exceeds 500 characters.", document.id)
    for query in bundle.queries:
        if not query.text.strip():
            add("error", "EMPTY_QUERY_TEXT", "Query text is empty or whitespace.", query.id)
        if len(query.text) > 20_000:
            add("warning", "LONG_QUERY_TEXT", "Query exceeds 20,000 characters.", query.id)

    def normalized_text(value: str) -> str:
        return " ".join(value.casefold().split())

    seen_document_text: dict[str, str] = {}
    for document in bundle.documents:
        key = normalized_text(document.text)
        if not key:
            continue
        if key in seen_document_text:
            add(
                "warning",
                "DUPLICATE_DOCUMENT_TEXT",
                f"Document text duplicates document '{seen_document_text[key]}' after case/whitespace normalization; "
                "verify whether this is intentional or ambiguous duplicate evidence.",
                document.id,
            )
        else:
            seen_document_text[key] = document.id

    seen_query_text: dict[str, str] = {}
    for query in bundle.queries:
        key = normalized_text(query.text)
        if not key:
            continue
        if key in seen_query_text:
            add(
                "warning",
                "DUPLICATE_QUERY_TEXT",
                f"Query text duplicates query '{seen_query_text[key]}' after case/whitespace normalization; "
                "confirm that repeated phrasing is intentional rather than an ambiguity or accidental copy.",
                query.id,
            )
        else:
            seen_query_text[key] = query.id

    title_owners: dict[str, str] = {}
    for document in bundle.documents:
        key = normalized_text(document.title)
        if len(key) >= 20 and key not in title_owners:
            title_owners[key] = document.id
    for query in bundle.queries:
        matched_document = title_owners.get(normalized_text(query.text))
        if matched_document is not None:
            add(
                "warning",
                "AMBIGUOUS_QUERY_TITLE_MATCH",
                f"Query text exactly matches document title '{matched_document}' after case/whitespace normalization; "
                "verify whether this is accidental answer leakage or an ambiguous query.",
                query.id,
            )

    seen_judgments: dict[tuple[str, str], int] = {}
    for judgment in bundle.judgments:
        key = (judgment.query_id, judgment.document_id)
        if judgment.query_id not in queries:
            add("error", "QREL_UNKNOWN_QUERY", f"Judgment references unknown query '{judgment.query_id}'.", judgment.query_id)
        if judgment.document_id not in documents:
            add(
                "error",
                "QREL_UNKNOWN_DOCUMENT",
                f"Judgment references unknown document '{judgment.document_id}'.",
                judgment.query_id,
            )
        if key in seen_judgments:
            if seen_judgments[key] != judgment.grade:
                add(
                    "error",
                    "QREL_CONFLICTING_GRADE",
                    f"Conflicting grades for query '{judgment.query_id}' and document '{judgment.document_id}'.",
                    judgment.query_id,
                )
            else:
                add(
                    "warning",
                    "QREL_DUPLICATE",
                    f"Duplicate judgment for query '{judgment.query_id}' and document '{judgment.document_id}'.",
                    judgment.query_id,
                )
        else:
            seen_judgments[key] = judgment.grade

    for query in bundle.queries:
        relevant = [
            judgment
            for judgment in bundle.judgments
            if judgment.query_id == query.id and judgment.grade > 0
        ]
        if not relevant:
            add("warning", "QUERY_WITHOUT_RELEVANT_DOCUMENTS", "Query has no positive relevance judgment.", query.id)
        if query.access_context is not None:
            for judgment in relevant:
                document = documents.get(judgment.document_id)
                if document and not _document_allows(document, query.access_context):
                    add(
                        "error",
                        "QREL_NOT_ACCESSIBLE",
                        f"Relevant document '{judgment.document_id}' is not accessible to the query principal '{query.access_context.principal}'.",
                        query.id,
                    )
        elif any(
            (document := documents.get(judgment.document_id)) is not None
            and document.allowed_principals is not None
            for judgment in relevant
        ):
            add(
                "warning",
                "ACL_QUERY_WITHOUT_CONTEXT",
                "A relevant document has an ACL but the query has no access_context; providers may evaluate an unrestricted view.",
                query.id,
            )
        if query.expected_answer and not relevant:
            add(
                "warning",
                "EXPECTED_ANSWER_WITHOUT_POSITIVE_QREL",
                "Query provides an expected_answer but no positive relevance judgment; lexical reference overlap may look defined while retrieval recall is undefined.",
                query.id,
            )
        evidence_ids: set[str] = set()
        for evidence in query.supporting_evidence:
            if evidence.document_id is None:
                continue
            if evidence.document_id in evidence_ids:
                add(
                    "warning",
                    "SUPPORTING_EVIDENCE_DUPLICATE_DOCUMENT",
                    f"Query repeats supporting evidence for document '{evidence.document_id}'.",
                    query.id,
                )
            evidence_ids.add(evidence.document_id)
            cited_document = documents.get(evidence.document_id)
            if cited_document is None:
                add(
                    "error",
                    "SUPPORTING_EVIDENCE_UNKNOWN_DOCUMENT",
                    f"Supporting evidence references unknown document '{evidence.document_id}'.",
                    query.id,
                )
            elif query.access_context is not None and not _document_allows(cited_document, query.access_context):
                add(
                    "error",
                    "SUPPORTING_EVIDENCE_NOT_ACCESSIBLE",
                    f"Supporting evidence document '{evidence.document_id}' is not accessible to the query principal.",
                    query.id,
                )

    if bundle.manifest.languages:
        declared_languages = {language.casefold() for language in bundle.manifest.languages}
        for record in [*bundle.documents, *bundle.queries]:
            if record.language.casefold() not in declared_languages:
                add(
                    "warning",
                    "LANGUAGE_NOT_DECLARED",
                    f"Record language '{record.language}' is not listed in manifest.languages.",
                    record.id,
                )
    seen_titles: dict[str, str] = {}
    for document in bundle.documents:
        title_key = normalized_text(document.title)
        if not title_key:
            continue
        if title_key in seen_titles:
            add(
                "warning",
                "DUPLICATE_DOCUMENT_TITLE",
                f"Document title duplicates document '{seen_titles[title_key]}' after case/whitespace normalization; verify that distinct documents remain identifiable.",
                document.id,
            )
        else:
            seen_titles[title_key] = document.id
    judged_document_ids = {judgment.document_id for judgment in bundle.judgments}
    unjudged_documents = sum(1 for document in bundle.documents if document.id not in judged_document_ids)
    if unjudged_documents:
        add(
            "info",
            "UNJUDGED_DOCUMENTS",
            f"{unjudged_documents} document(s) have no judgment in this dataset; unjudged documents are non-relevant for metrics and cannot evidence coverage.",
        )
    if bundle.judgments and not any(judgment.grade > 1 for judgment in bundle.judgments):
        add(
            "info",
            "BINARY_ONLY_JUDGMENTS",
            "No judgment has grade > 1; graded nDCG still computes but reduces to binary relevance.",
        )

    if bundle.manifest.synthetic:
        add(
            "info",
            "SYNTHETIC_DATA",
            "Synthetic data is useful for validation and regression tests, not as evidence of real enterprise performance.",
        )
    if not bundle.documents:
        add("error", "EMPTY_CORPUS", "Dataset corpus contains no documents.")
    if not bundle.queries:
        add("error", "EMPTY_QUERIES", "Dataset contains no queries.")
    if not bundle.judgments:
        add("error", "EMPTY_QRELS", "Dataset contains no relevance judgments.")

    counts = Counter(issue.severity for issue in issues)
    return ValidationReport(
        valid=counts.get("error", 0) == 0,
        issue_counts={"error": counts.get("error", 0), "warning": counts.get("warning", 0), "info": counts.get("info", 0)},
        issues=issues,
    )


def _jsonl_text(items: Iterable[BaseModel]) -> str:
    return "".join(item.model_dump_json() + "\n" for item in items)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise DatasetValidationError(f"Required JSONL file is missing: {path.name}")
    records: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError("each line must be a JSON object")
            records.append(value)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        raise DatasetValidationError(f"Invalid JSONL in {path.name}: {exc}") from exc
    return records


def _parse_relevance_grade(value: Any, *, where: str) -> int:
    """Parse a numeric qrel grade without letting malformed values escape."""

    if value is None or (isinstance(value, str) and not value.strip()):
        raise DatasetValidationError(f"Missing relevance grade in {where}")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise DatasetValidationError(f"Non-numeric relevance grade in {where}") from exc
    if not math.isfinite(numeric):
        raise DatasetValidationError(f"Non-finite relevance grade in {where}")
    try:
        grade = int(numeric)
    except (OverflowError, ValueError) as exc:  # defensive; finite floats fit after int below
        raise DatasetValidationError(f"Invalid relevance grade in {where}") from exc
    return max(0, grade)


def _read_csv_table(
    path: Path, *, delimiter: str = ",", label: str
) -> tuple[list[str], list[dict[str, str | None]]]:
    """Read a CSV/TSV table and turn decoding/parser errors into a user-facing validation error."""

    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            rows = list(reader)
            return list(reader.fieldnames or []), rows
    except (OSError, UnicodeError, csv.Error) as exc:
        raise DatasetValidationError(f"Invalid {label}: {exc}") from exc


def _json_array_field(raw: dict[str, Any], key: str) -> list[Any]:
    value = raw.get(key, [])
    if not isinstance(value, list):
        raise DatasetValidationError(f"Dataset JSON field '{key}' must be an array.")
    return value


def _beir_metadata(row: dict[str, Any], *, record_kind: str) -> dict[str, Any]:
    value = row.get("metadata")
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise DatasetValidationError(f"Invalid BEIR {record_kind} record: metadata must be an object.")
    return value


def _manifest(
    *,
    dataset_id: str,
    version: str,
    name: str,
    description: str = "",
    synthetic: bool = False,
    license_name: str = "unspecified",
    source: str | None = None,
    tags: list[str] | None = None,
) -> DatasetManifest:
    try:
        return DatasetManifest(
            id=dataset_id,
            version=version,
            name=name,
            description=description,
            synthetic=synthetic,
            license=license_name,
            source=source,
            tags=tags or [],
        )
    except ValidationError as exc:
        raise DatasetValidationError(f"Invalid dataset identifier or version: {exc}") from exc


def _parse_boolish(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _parse_json_field(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    return json.loads(str(value))


def _choose_manifest(
    *,
    data: dict[str, Any] | None,
    dataset_id: str,
    version: str,
    name: str | None,
    source: str,
    default_synthetic: bool = False,
) -> DatasetManifest:
    if data:
        data = dict(data)
        data["id"] = dataset_id
        data["version"] = version
        data["name"] = name or data.get("name") or dataset_id
        data["source"] = data.get("source") or source
        try:
            return DatasetManifest.model_validate(data)
        except ValidationError as exc:
            raise DatasetValidationError(f"Invalid dataset manifest: {exc}") from exc
    return _manifest(
        dataset_id=dataset_id,
        version=version,
        name=name or dataset_id,
        source=source,
        synthetic=default_synthetic,
    )


_EXPORT_MANIFEST_FILE = "dataset-manifest.json"
_BEIR_EXTENSION_FILE = "copilot-rag-extensions.json"


def _export_manifest(bundle: DatasetBundle) -> dict[str, Any]:
    manifest = bundle.manifest.model_copy(update={"content_sha256": content_sha256(bundle)})
    return manifest.model_dump(mode="json")


def _read_export_manifest(path: Path) -> dict[str, Any] | None:
    sidecar = path / _EXPORT_MANIFEST_FILE
    if not sidecar.exists():
        return None
    try:
        raw = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError) as exc:
        raise DatasetValidationError(f"Invalid dataset export manifest: {exc}") from exc
    if not isinstance(raw, dict):
        raise DatasetValidationError("Dataset export manifest must be a JSON object.")
    return raw


def _verify_export_checksum(bundle: DatasetBundle) -> None:
    if bundle.manifest.content_sha256 and bundle.manifest.content_sha256 != content_sha256(bundle):
        raise DatasetValidationError("Exported dataset content does not match its manifest checksum.")


def load_canonical_dir(path: Path) -> DatasetBundle:
    manifest_path = path / "manifest.json"
    try:
        manifest = DatasetManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise DatasetValidationError(f"Invalid manifest.json: {exc}") from exc
    try:
        documents = [Document.model_validate(row) for row in _read_jsonl(path / "corpus.jsonl")]
        queries = [Query.model_validate(row) for row in _read_jsonl(path / "queries.jsonl")]
        judgments = [RelevanceJudgment.model_validate(row) for row in _read_jsonl(path / "qrels.jsonl")]
    except ValidationError as exc:
        raise DatasetValidationError(f"Dataset record does not match the v{manifest.schema_version} contract: {exc}") from exc
    bundle = DatasetBundle(manifest=manifest, documents=documents, queries=queries, judgments=judgments)
    digest = content_sha256(bundle)
    if manifest.content_sha256 and manifest.content_sha256 != digest:
        raise DatasetValidationError(
            "Dataset content does not match its manifest checksum; re-import or regenerate the dataset."
        )
    return bundle


def _load_beir(path: Path, *, dataset_id: str, version: str, name: str | None) -> DatasetBundle:
    corpus_rows = _read_jsonl(path / "corpus.jsonl")
    query_rows = _read_jsonl(path / "queries.jsonl")
    documents: list[Document] = []
    for row in corpus_rows:
        metadata = _beir_metadata(row, record_kind="corpus")
        record = {
            "id": str(row.get("_id", row.get("id", ""))),
            "title": row.get("title") or "",
            "text": row.get("text") or "",
            "language": row.get("language") or metadata.get("language") or "en",
            "uri": row.get("uri"),
            "metadata": metadata,
        }
        try:
            documents.append(Document.model_validate(record))
        except ValidationError as exc:
            raise DatasetValidationError(f"Invalid BEIR corpus record: {exc}") from exc
    queries: list[Query] = []
    for row in query_rows:
        metadata = _beir_metadata(row, record_kind="query")
        difficulty = metadata.get("difficulty", "unspecified")
        if difficulty not in {"easy", "medium", "hard", "unspecified"}:
            difficulty = "unspecified"
        record = {
            "id": str(row.get("_id", row.get("id", ""))),
            "text": row.get("text") or "",
            "language": row.get("language") or metadata.get("language") or "en",
            "category": metadata.get("category", "uncategorized"),
            "difficulty": difficulty,
            "expected_answer": metadata.get("expected_answer"),
            "metadata": metadata,
        }
        try:
            queries.append(Query.model_validate(record))
        except ValidationError as exc:
            raise DatasetValidationError(f"Invalid BEIR query record: {exc}") from exc

    qrel_files: list[Path] = []
    if (path / "qrels.tsv").exists():
        qrel_files.append(path / "qrels.tsv")
    qrel_dir = path / "qrels"
    if qrel_dir.is_dir():
        qrel_files.extend(sorted(qrel_dir.glob("*.tsv")))
    if not qrel_files and (path / "qrels.test.tsv").exists():
        qrel_files.append(path / "qrels.test.tsv")
    judgments: list[RelevanceJudgment] = []
    for file in qrel_files:
        fieldnames, rows = _read_csv_table(file, delimiter="\t", label=f"BEIR qrels {file.name}")
        if not fieldnames:
            continue
        fields = set(fieldnames)
        # BEIR uses query-id, corpus-id, score; accept TREC-style aliases too.
        query_key = next((key for key in ("query-id", "query_id", "qid") if key in fields), None)
        doc_key = next((key for key in ("corpus-id", "corpus_id", "doc_id", "docno") if key in fields), None)
        grade_key = next((key for key in ("score", "grade", "relevance") if key in fields), None)
        if not (query_key and doc_key and grade_key):
            raise DatasetValidationError(f"Unrecognized qrels columns in {file.name}")
        for row in rows:
            grade = _parse_relevance_grade(row[grade_key], where=file.name)
            try:
                judgments.append(
                    RelevanceJudgment(
                        query_id=str(row[query_key]), document_id=str(row[doc_key]), grade=max(0, grade)
                    )
                )
            except ValidationError as exc:
                raise DatasetValidationError(f"Invalid BEIR qrel record in {file.name}: {exc}") from exc
    manifest = _choose_manifest(
        data=None,
        dataset_id=dataset_id,
        version=version,
        name=name,
        source=f"beir:{path}",
    )
    standard = DatasetBundle(manifest=manifest, documents=documents, queries=queries, judgments=judgments)
    extension_path = path / _BEIR_EXTENSION_FILE
    if not extension_path.exists():
        return standard
    try:
        extended = DatasetBundle.model_validate_json(extension_path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise DatasetValidationError(f"Invalid BEIR extension sidecar: {exc}") from exc
    standard_docs = {doc.id: (doc.title, doc.text) for doc in standard.documents}
    extended_docs = {doc.id: (doc.title, doc.text) for doc in extended.documents}
    standard_queries = {query.id: query.text for query in standard.queries}
    extended_queries = {query.id: query.text for query in extended.queries}
    standard_qrels = [
        (judgment.query_id, judgment.document_id, judgment.grade)
        for judgment in standard.judgments
    ]
    extended_qrels = [
        (judgment.query_id, judgment.document_id, judgment.grade)
        for judgment in extended.judgments
    ]
    if (
        standard_docs != extended_docs
        or standard_queries != extended_queries
        or sorted(standard_qrels) != sorted(extended_qrels)
    ):
        raise DatasetValidationError("Standard BEIR files do not match the preserved extension sidecar.")
    extended_manifest = extended.manifest.model_copy(
        update={
            "id": dataset_id,
            "version": version,
            "name": name or extended.manifest.name,
        }
    )
    bundle = extended.model_copy(update={"manifest": extended_manifest})
    _verify_export_checksum(bundle)
    return bundle


def _parse_relevant_documents(value: Any) -> list[RelevanceJudgment]:
    if isinstance(value, list):
        return [RelevanceJudgment.model_validate(item) for item in value]
    result: list[RelevanceJudgment] = []
    if value is None or str(value).strip() == "":
        return result
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return _parse_relevant_documents(parsed)
        except json.JSONDecodeError:
            pass
        for token in value.split("|"):
            token = token.strip()
            if not token:
                continue
            doc_id, separator, grade = token.rpartition(":")
            if separator and grade.isdigit():
                result.append(RelevanceJudgment(query_id="", document_id=doc_id, grade=int(grade)))
            else:
                result.append(RelevanceJudgment(query_id="", document_id=token, grade=1))
    return result


def _load_csv(path: Path, *, dataset_id: str, version: str, name: str | None) -> DatasetBundle:
    manifest_data = _read_export_manifest(path)
    doc_path = path / "documents.csv"
    query_path = path / "queries.csv"
    if not doc_path.exists() or not query_path.exists():
        raise DatasetValidationError("CSV import requires documents.csv and queries.csv")
    documents: list[Document] = []
    _, document_rows = _read_csv_table(doc_path, label="CSV documents.csv")
    for row in document_rows:
        try:
            documents.append(
                Document(
                    id=row.get("id", ""),
                    title=row.get("title") or "",
                    text=row.get("text") or "",
                    language=row.get("language") or "en",
                    uri=row.get("uri") or None,
                    metadata=_parse_json_field(row.get("metadata_json"), {}),
                    identifiers=_parse_json_field(row.get("identifiers_json"), {}),
                    allowed_principals=(
                        _parse_json_field(row.get("allowed_principals_json"), None)
                        if row.get("allowed_principals_json") not in (None, "")
                        else None
                    ),
                )
            )
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            raise DatasetValidationError(f"Invalid CSV document row: {exc}") from exc
    judgments: list[RelevanceJudgment] = []
    queries: list[Query] = []
    _, query_rows = _read_csv_table(query_path, label="CSV queries.csv")
    for row in query_rows:
        query_id = row.get("id", "")
        try:
            filters = _parse_json_field(row.get("filters_json"), {})
            access_context = (
                _parse_json_field(row.get("access_context_json"), None)
                if row.get("access_context_json") not in (None, "")
                else None
            )
            evidence = _parse_json_field(row.get("supporting_evidence_json"), [])
            if not isinstance(evidence, list):
                raise DatasetValidationError(
                    "CSV query supporting_evidence_json must decode to a JSON array."
                )
            difficulty = row.get("difficulty") or "unspecified"
            if difficulty not in {"easy", "medium", "hard", "unspecified"}:
                difficulty = "unspecified"
            queries.append(
                Query(
                    id=query_id,
                    text=row.get("text") or "",
                    language=row.get("language") or "en",
                    category=row.get("category") or "uncategorized",
                    difficulty=difficulty,
                    expected_answer=row.get("expected_answer") or None,
                    supporting_evidence=[SupportingEvidence.model_validate(item) for item in evidence],
                    filters=filters,
                    access_context=AccessContext.model_validate(access_context) if access_context else None,
                    metadata=_parse_json_field(row.get("metadata_json"), {}),
                )
            )
            for judgment in _parse_relevant_documents(row.get("relevant_documents")):
                judgments.append(judgment.model_copy(update={"query_id": query_id}))
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            raise DatasetValidationError(f"Invalid CSV query row: {exc}") from exc
    qrel_path = path / "qrels.csv"
    if qrel_path.exists():
        # Explicit qrels.csv replaces inline relevant_documents when present.
        judgments = []
        _, qrel_rows = _read_csv_table(qrel_path, label="CSV qrels.csv")
        for row in qrel_rows:
            grade = _parse_relevance_grade(row.get("grade"), where="CSV qrels.csv")
            try:
                judgments.append(
                    RelevanceJudgment(
                        query_id=row.get("query_id", ""),
                        document_id=row.get("document_id", ""),
                        grade=grade,
                        rationale=row.get("rationale") or None,
                    )
                )
            except ValidationError as exc:
                raise DatasetValidationError(f"Invalid CSV qrel row: {exc}") from exc
    manifest = _choose_manifest(
        data=manifest_data,
        dataset_id=dataset_id,
        version=version,
        name=name,
        source=f"csv:{path}",
    )
    bundle = DatasetBundle(manifest=manifest, documents=documents, queries=queries, judgments=judgments)
    _verify_export_checksum(bundle)
    return bundle


def _parse_parquet_allowed_principals(value: Any) -> list[str] | None:
    """Preserve native empty lists (deny-all) without widening them to None."""

    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    parsed = _parse_json_field(value, None)
    if parsed is None:
        return None
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise DatasetValidationError(
            "Parquet allowed_principals_json must be null or a JSON array of principal strings."
        )
    return parsed


def _load_parquet(path: Path, *, dataset_id: str, version: str, name: str | None) -> DatasetBundle:
    manifest_data = _read_export_manifest(path)
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise DatasetValidationError("Parquet import requires pyarrow") from exc
    doc_path = path / "documents.parquet"
    query_path = path / "queries.parquet"
    if not doc_path.exists() or not query_path.exists():
        raise DatasetValidationError("Parquet import requires documents.parquet and queries.parquet")
    try:
        document_rows = pq.read_table(doc_path).to_pylist()
    except Exception as exc:
        raise DatasetValidationError(f"Invalid Parquet documents file: {exc}") from exc
    documents: list[Document] = []
    for row in document_rows:
        try:
            documents.append(
                Document(
                    id=str(row.get("id", "")),
                    title=row.get("title") or "",
                    text=row.get("text") or "",
                    language=row.get("language") or "en",
                    uri=row.get("uri") or None,
                    metadata=_parse_json_field(row.get("metadata_json"), {}),
                    identifiers=_parse_json_field(row.get("identifiers_json"), {}),
                    allowed_principals=_parse_parquet_allowed_principals(
                        row.get("allowed_principals_json")
                    ),
                )
            )
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            raise DatasetValidationError(f"Invalid Parquet document row: {exc}") from exc
    queries: list[Query] = []
    try:
        query_table_rows = pq.read_table(query_path).to_pylist()
    except Exception as exc:
        raise DatasetValidationError(f"Invalid Parquet queries file: {exc}") from exc
    for row in query_table_rows:
        try:
            evidence = _parse_json_field(row.get("supporting_evidence_json"), [])
            if not isinstance(evidence, list):
                raise DatasetValidationError(
                    "Parquet query supporting_evidence_json must decode to a JSON array."
                )
            difficulty = row.get("difficulty") or "unspecified"
            if difficulty not in {"easy", "medium", "hard", "unspecified"}:
                difficulty = "unspecified"
            filters = _parse_json_field(row.get("filters_json"), {})
            access = _parse_json_field(row.get("access_context_json"), None)
            queries.append(
                Query(
                    id=str(row.get("id", "")),
                    text=row.get("text") or "",
                    language=row.get("language") or "en",
                    category=row.get("category") or "uncategorized",
                    difficulty=difficulty,
                    expected_answer=row.get("expected_answer") or None,
                    supporting_evidence=[SupportingEvidence.model_validate(item) for item in evidence],
                    filters=filters,
                    access_context=AccessContext.model_validate(access) if access else None,
                    metadata=_parse_json_field(row.get("metadata_json"), {}),
                )
            )
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            raise DatasetValidationError(f"Invalid Parquet query row: {exc}") from exc
    judgments: list[RelevanceJudgment] = []
    qrel_path = path / "qrels.parquet"
    if qrel_path.exists():
        try:
            qrel_table_rows = pq.read_table(qrel_path).to_pylist()
            for row in qrel_table_rows:
                judgments.append(RelevanceJudgment.model_validate(row))
        except ValidationError as exc:
            raise DatasetValidationError(f"Invalid Parquet qrels row: {exc}") from exc
        except Exception as exc:
            raise DatasetValidationError(f"Invalid Parquet qrels file: {exc}") from exc
    manifest = _choose_manifest(
        data=manifest_data,
        dataset_id=dataset_id,
        version=version,
        name=name,
        source=f"parquet:{path}",
    )
    bundle = DatasetBundle(manifest=manifest, documents=documents, queries=queries, judgments=judgments)
    _verify_export_checksum(bundle)
    return bundle


def _load_json_file(path: Path, *, dataset_id: str, version: str, name: str | None) -> DatasetBundle:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError) as exc:
        raise DatasetValidationError(f"Invalid dataset JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise DatasetValidationError("Dataset JSON must be an object with documents, queries, and judgments")
    raw_manifest = raw.get("manifest")
    if raw_manifest is not None and not isinstance(raw_manifest, dict):
        raise DatasetValidationError("Dataset JSON manifest must be an object when present.")
    manifest = _choose_manifest(
        data=raw_manifest,
        dataset_id=dataset_id,
        version=version,
        name=name,
        source=f"json:{path}",
    )
    document_values = _json_array_field(raw, "documents")
    query_values = _json_array_field(raw, "queries")
    judgment_values = _json_array_field(raw, "judgments")
    try:
        return DatasetBundle(
            manifest=manifest,
            documents=[Document.model_validate(item) for item in document_values],
            queries=[Query.model_validate(item) for item in query_values],
            judgments=[RelevanceJudgment.model_validate(item) for item in judgment_values],
        )
    except ValidationError as exc:
        raise DatasetValidationError(f"Dataset JSON does not match the contract: {exc}") from exc


def _load_jsonl_file(
    path: Path,
    *,
    dataset_id: str,
    version: str,
    name: str | None = None,
) -> DatasetBundle:
    rows = _read_jsonl(path)
    allowed_record_types = {"manifest", "document", "query", "judgment"}
    unsupported = sorted(
        {
            repr(row.get("record_type"))
            for row in rows
            if not isinstance(row.get("record_type"), str)
            or row.get("record_type") not in allowed_record_types
        }
    )
    if unsupported:
        raise DatasetValidationError(
            f"Unsupported combined JSONL record_type value(s): {', '.join(unsupported[:5])}."
        )
    manifest_data = next((row for row in rows if row.get("record_type") == "manifest"), None)
    if manifest_data is not None:
        manifest_data = {key: value for key, value in manifest_data.items() if key != "record_type"}
    try:
        documents = [Document.model_validate({k: v for k, v in row.items() if k != "record_type"}) for row in rows if row.get("record_type") == "document"]
        queries = [Query.model_validate({k: v for k, v in row.items() if k != "record_type"}) for row in rows if row.get("record_type") == "query"]
        judgments = [RelevanceJudgment.model_validate({k: v for k, v in row.items() if k != "record_type"}) for row in rows if row.get("record_type") == "judgment"]
    except ValidationError as exc:
        raise DatasetValidationError(f"Invalid combined JSONL record: {exc}") from exc
    if not (documents or queries or judgments):
        raise DatasetValidationError("Combined JSONL must contain record_type values document, query, and judgment")
    manifest = _choose_manifest(
        data=manifest_data,
        dataset_id=dataset_id,
        version=version,
        name=name,
        source=f"jsonl:{path}",
    )
    return DatasetBundle(manifest=manifest, documents=documents, queries=queries, judgments=judgments)


def load_any_dataset(
    source: str | Path,
    *,
    dataset_id: str,
    version: str = "1.0.0",
    name: str | None = None,
) -> DatasetBundle:
    """Auto-detect canonical, BEIR, JSON, JSONL, CSV, or Parquet layouts."""

    path = Path(source).expanduser().resolve()
    if not path.exists():
        raise NotFoundError(f"Dataset source not found: {path}")
    if path.is_dir():
        if (path / "manifest.json").exists():
            return load_canonical_dir(path)
        if (path / "corpus.jsonl").exists() and (path / "queries.jsonl").exists():
            return _load_beir(path, dataset_id=dataset_id, version=version, name=name)
        if (path / "documents.parquet").exists():
            return _load_parquet(path, dataset_id=dataset_id, version=version, name=name)
        if (path / "documents.csv").exists():
            return _load_csv(path, dataset_id=dataset_id, version=version, name=name)
        if (path / "dataset.json").is_file():
            return _load_json_file(
                path / "dataset.json", dataset_id=dataset_id, version=version, name=name
            )
        if (path / "dataset.jsonl").is_file():
            return _load_jsonl_file(
                path / "dataset.jsonl", dataset_id=dataset_id, version=version, name=name
            )
        raise DatasetValidationError(
            "Unrecognized dataset directory. Expected canonical manifest, combined dataset.json/dataset.jsonl, "
            "BEIR corpus/queries, Parquet, or CSV files."
        )
    suffix = path.suffix.lower()
    if suffix == ".json":
        return _load_json_file(path, dataset_id=dataset_id, version=version, name=name)
    if suffix == ".jsonl":
        return _load_jsonl_file(path, dataset_id=dataset_id, version=version, name=name)
    raise DatasetValidationError(f"Unsupported dataset file type: {suffix or '(none)'}")


def dataset_stats(bundle: DatasetBundle) -> dict[str, Any]:
    languages = Counter(doc.language for doc in bundle.documents)
    query_languages = Counter(query.language for query in bundle.queries)
    categories = Counter(query.category for query in bundle.queries)
    difficulties = Counter(query.difficulty for query in bundle.queries)
    grade_counts = Counter(judgment.grade for judgment in bundle.judgments)
    relevant = [judgment for judgment in bundle.judgments if judgment.grade > 0]
    per_query = Counter(judgment.query_id for judgment in relevant)
    return {
        "documents": len(bundle.documents),
        "queries": len(bundle.queries),
        "judgments": len(bundle.judgments),
        "positive_judgments": len(relevant),
        "multi_positive_queries": sum(1 for count in per_query.values() if count > 1),
        "multi_hop_queries": sum(
            1
            for query in bundle.queries
            if query.metadata.get("multi_hop") is True or query.category == "multi-hop"
        ),
        "synthetic": bundle.manifest.synthetic,
        "document_languages": dict(sorted(languages.items())),
        "query_languages": dict(sorted(query_languages.items())),
        "categories": dict(sorted(categories.items())),
        "difficulties": dict(sorted(difficulties.items())),
        "grade_distribution": {str(key): value for key, value in sorted(grade_counts.items())},
        "has_acl": any(doc.allowed_principals is not None for doc in bundle.documents),
        "has_filters": sum(1 for query in bundle.queries if query.filters),
        "corpus_words": sum(len(doc.text.split()) for doc in bundle.documents),
        "datasheet_present": bundle.manifest.datasheet is not None,
    }


def _write_canonical_dir(target: Path, bundle: DatasetBundle, *, exist_ok: bool = False) -> None:
    target.mkdir(parents=True, exist_ok=exist_ok)
    (target / "manifest.json").write_text(
        json.dumps(bundle.manifest.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (target / "corpus.jsonl").write_text(_jsonl_text(bundle.documents), encoding="utf-8")
    (target / "queries.jsonl").write_text(_jsonl_text(bundle.queries), encoding="utf-8")
    (target / "qrels.jsonl").write_text(_jsonl_text(bundle.judgments), encoding="utf-8")


def write_export(target: Path, bundle: DatasetBundle, format_name: DatasetFormat) -> list[str]:
    """Write a dataset export. Returns the list of created relative files."""

    target.mkdir(parents=True, exist_ok=True)
    files: list[str] = []
    if format_name == "json":
        file = target / "dataset.json"
        file.write_text(
            json.dumps(bundle.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        files.append(file.name)
    elif format_name == "jsonl":
        file = target / "dataset.jsonl"
        with file.open("w", encoding="utf-8") as handle:
            manifest = dict(bundle.manifest.model_dump(mode="json"))
            manifest["record_type"] = "manifest"
            handle.write(json.dumps(manifest, ensure_ascii=False) + "\n")
            for record_type, items in (
                ("document", bundle.documents),
                ("query", bundle.queries),
                ("judgment", bundle.judgments),
            ):
                for item in items:
                    data = item.model_dump(mode="json")
                    data["record_type"] = record_type
                    handle.write(json.dumps(data, ensure_ascii=False) + "\n")
        files.append(file.name)
    elif format_name == "beir":
        (target / "corpus.jsonl").write_text(
            "".join(
                json.dumps({"_id": doc.id, "title": doc.title, "text": doc.text}, ensure_ascii=False) + "\n"
                for doc in bundle.documents
            ),
            encoding="utf-8",
        )
        (target / "queries.jsonl").write_text(
            "".join(
                json.dumps({"_id": query.id, "text": query.text}, ensure_ascii=False) + "\n"
                for query in bundle.queries
            ),
            encoding="utf-8",
        )
        qrels_dir = target / "qrels"
        qrels_dir.mkdir(exist_ok=True)
        with (qrels_dir / "test.tsv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
            writer.writerow(["query-id", "corpus-id", "score"])
            for judgment in bundle.judgments:
                writer.writerow([judgment.query_id, judgment.document_id, judgment.grade])
        extended = bundle.model_copy(
            update={
                "manifest": bundle.manifest.model_copy(
                    update={"content_sha256": content_sha256(bundle)}
                )
            }
        )
        (target / _BEIR_EXTENSION_FILE).write_text(
            json.dumps(extended.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        files.extend(["corpus.jsonl", "queries.jsonl", "qrels/test.tsv", _BEIR_EXTENSION_FILE])
    elif format_name == "csv":
        doc_fields = ["id", "title", "text", "language", "uri", "metadata_json", "identifiers_json", "allowed_principals_json"]
        with (target / "documents.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=doc_fields, lineterminator="\n")
            writer.writeheader()
            for doc in bundle.documents:
                writer.writerow(
                    {
                        "id": doc.id,
                        "title": doc.title,
                        "text": doc.text,
                        "language": doc.language,
                        "uri": doc.uri or "",
                        "metadata_json": canonical_json(doc.metadata),
                        "identifiers_json": canonical_json(doc.identifiers),
                        "allowed_principals_json": "" if doc.allowed_principals is None else canonical_json(doc.allowed_principals),
                    }
                )
        query_fields = [
            "id", "text", "language", "category", "difficulty", "expected_answer",
            "supporting_evidence_json", "filters_json", "access_context_json", "metadata_json",
        ]
        with (target / "queries.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=query_fields, lineterminator="\n")
            writer.writeheader()
            for query in bundle.queries:
                writer.writerow(
                    {
                        "id": query.id,
                        "text": query.text,
                        "language": query.language,
                        "category": query.category,
                        "difficulty": query.difficulty,
                        "expected_answer": query.expected_answer or "",
                        "supporting_evidence_json": canonical_json(
                            [item.model_dump(mode="json") for item in query.supporting_evidence]
                        ),
                        "filters_json": canonical_json(query.filters),
                        "access_context_json": canonical_json(query.access_context.model_dump(mode="json"))
                        if query.access_context
                        else "",
                        "metadata_json": canonical_json(query.metadata),
                    }
                )
        with (target / "qrels.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["query_id", "document_id", "grade", "rationale"], lineterminator="\n")
            writer.writeheader()
            for judgment in bundle.judgments:
                writer.writerow(
                    {
                        "query_id": judgment.query_id,
                        "document_id": judgment.document_id,
                        "grade": judgment.grade,
                        "rationale": judgment.rationale or "",
                    }
                )
        (target / _EXPORT_MANIFEST_FILE).write_text(
            json.dumps(_export_manifest(bundle), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        files.extend(["documents.csv", "queries.csv", "qrels.csv", _EXPORT_MANIFEST_FILE])
    elif format_name == "parquet":
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError as exc:  # pragma: no cover
            raise DatasetValidationError("Parquet export requires pyarrow") from exc
        document_rows = [
            {
                "id": doc.id, "title": doc.title, "text": doc.text, "language": doc.language, "uri": doc.uri,
                "metadata_json": canonical_json(doc.metadata), "identifiers_json": canonical_json(doc.identifiers),
                "allowed_principals_json": None if doc.allowed_principals is None else canonical_json(doc.allowed_principals),
            }
            for doc in bundle.documents
        ]
        query_rows = [
            {
                "id": query.id, "text": query.text, "language": query.language, "category": query.category,
                "difficulty": query.difficulty, "expected_answer": query.expected_answer,
                "supporting_evidence_json": canonical_json([item.model_dump(mode="json") for item in query.supporting_evidence]),
                "filters_json": canonical_json(query.filters),
                "access_context_json": canonical_json(query.access_context.model_dump(mode="json")) if query.access_context else None,
                "metadata_json": canonical_json(query.metadata),
            }
            for query in bundle.queries
        ]
        judgment_rows = [judgment.model_dump(mode="json") for judgment in bundle.judgments]
        pq.write_table(pa.Table.from_pylist(document_rows), target / "documents.parquet")
        pq.write_table(pa.Table.from_pylist(query_rows), target / "queries.parquet")
        pq.write_table(pa.Table.from_pylist(judgment_rows), target / "qrels.parquet")
        (target / _EXPORT_MANIFEST_FILE).write_text(
            json.dumps(_export_manifest(bundle), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        files.extend(
            ["documents.parquet", "queries.parquet", "qrels.parquet", _EXPORT_MANIFEST_FILE]
        )
    else:
        raise DatasetValidationError(f"Unsupported export format: {format_name}")
    return files


class DatasetStore:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def _resolve_dir(self, dataset_id: str, version: str | None = None) -> tuple[Path, DatasetManifest]:
        def safe_component(value: str, label: str) -> str:
            if value in {".", ".."} or not _SAFE_DATASET_COMPONENT.match(value):
                raise NotFoundError(f"Invalid {label}: {value!r}")
            return value

        dataset_id = safe_component(dataset_id, "dataset id")
        if version is not None:
            version = safe_component(version, "dataset version")
        base = self.workspace.datasets_dir / dataset_id
        if version is None:
            candidates: list[tuple[DatasetManifest, Path]] = []
            if base.is_dir():
                for manifest_path in sorted(base.glob("*/manifest.json")):
                    try:
                        manifest = DatasetManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
                    except (OSError, ValidationError):
                        continue
                    candidates.append((manifest, manifest_path.parent))
            if not candidates:
                raise NotFoundError(f"Dataset not found: {dataset_id}")
            candidates.sort(key=lambda pair: pair[0].created_at, reverse=True)
            return candidates[0][1], candidates[0][0]
        target = self.workspace.dataset_version_dir(dataset_id, version)
        manifest_path = target / "manifest.json"
        if not manifest_path.exists():
            raise NotFoundError(f"Dataset version not found: {dataset_id}@{version}")
        try:
            manifest = DatasetManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as exc:
            raise DatasetValidationError(f"Invalid dataset manifest: {exc}") from exc
        return target, manifest

    def load(self, dataset_id: str, version: str | None = None) -> DatasetBundle:
        with _dataset_lock(self._lock_path(dataset_id), exclusive=False):
            directory, _ = self._resolve_dir(dataset_id, version)
            bundle = load_canonical_dir(directory)
            computed = content_sha256(bundle)
            if bundle.manifest.content_sha256 and bundle.manifest.content_sha256 != computed:
                raise DatasetValidationError("Dataset checksum mismatch")
            return bundle

    def resolve_manifest(self, dataset_id: str, version: str | None = None) -> DatasetManifest:
        with _dataset_lock(self._lock_path(dataset_id), exclusive=False):
            return self._resolve_dir(dataset_id, version)[1]

    def _lock_path(self, dataset_id: str) -> Path:
        return self.workspace.datasets_dir / f".{dataset_id}.lock"

    def _history_path(self, dataset_id: str, version: str, content_sha: str | None = None) -> Path:
        for value, label in ((dataset_id, "dataset id"), (version, "dataset version")):
            if value in {".", ".."} or not _SAFE_DATASET_COMPONENT.match(value):
                raise NotFoundError(f"Invalid {label}: {value!r}")
        root = self.workspace.datasets_dir / ".history" / dataset_id / version
        if content_sha is not None:
            if not re.fullmatch(r"[0-9a-f]{64}", content_sha):
                raise NotFoundError(f"Invalid dataset revision digest: {content_sha!r}")
            root = root / content_sha
        return root

    def _archive_current_revision(
        self, target: Path, dataset_id: str, version: str, replacement_sha: str | None
    ) -> None:
        """Keep a content-addressed copy of an existing version before replacing it."""
        manifest_path = target / "manifest.json"
        try:
            old_manifest = DatasetManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError):
            return
        digest = old_manifest.content_sha256
        if not digest or not re.fullmatch(r"[0-9a-f]{64}", digest) or digest == replacement_sha:
            return
        archive = self._history_path(dataset_id, version, digest)
        if archive.exists():
            return
        archive.parent.mkdir(parents=True, exist_ok=True)
        snapshot = Path(tempfile.mkdtemp(prefix=f".archive-{digest[:12]}-", dir=archive.parent))
        try:
            shutil.copytree(target, snapshot, dirs_exist_ok=True)
            snapshot.rename(archive)
        finally:
            if snapshot.exists():
                shutil.rmtree(snapshot, ignore_errors=True)

    def list_history(self, dataset_id: str, version: str) -> list[DatasetManifest]:
        """Return archived manifests for a dataset version, oldest first."""
        with _dataset_lock(self._lock_path(dataset_id), exclusive=False):
            root = self._history_path(dataset_id, version)
            if not root.is_dir():
                return []
            manifests: list[DatasetManifest] = []
            for entry in root.iterdir():
                if not entry.is_dir() or not re.fullmatch(r"[0-9a-f]{64}", entry.name):
                    continue
                try:
                    manifest = DatasetManifest.model_validate_json(
                        (entry / "manifest.json").read_text(encoding="utf-8")
                    )
                except (OSError, ValidationError):
                    continue
                if manifest.content_sha256 == entry.name:
                    manifests.append(manifest)
            manifests.sort(key=lambda item: (item.created_at, item.content_sha256 or ""))
            return manifests

    def load_history(self, dataset_id: str, version: str, content_sha: str) -> DatasetBundle:
        """Load a verified archived revision without changing the current version."""
        with _dataset_lock(self._lock_path(dataset_id), exclusive=False):
            archive = self._history_path(dataset_id, version, content_sha)
            if not archive.is_dir():
                raise NotFoundError(
                    f"Dataset history revision not found: {dataset_id}@{version}#{content_sha}"
                )
            bundle = load_canonical_dir(archive)
            if content_sha256(bundle) != content_sha:
                raise DatasetValidationError("Dataset history checksum mismatch")
            return bundle

    def save(self, bundle: DatasetBundle, *, replace: bool = False) -> DatasetManifest:
        validation = validate_bundle(bundle)
        if not validation.valid:
            raise DatasetValidationError(
                "Dataset validation failed with errors.", issues=[issue.model_dump() for issue in validation.issues]
            )
        manifest = bundle.manifest.model_copy(
            update={
                "languages": bundle.manifest.languages or normalized_languages(bundle),
                "content_sha256": content_sha256(bundle),
            }
        )
        stored_bundle = bundle.model_copy(update={"manifest": manifest})
        with _dataset_lock(self._lock_path(manifest.id), exclusive=True):
            return self._save_locked(stored_bundle, manifest, replace=replace)

    def _save_locked(
        self, stored_bundle: DatasetBundle, manifest: DatasetManifest, *, replace: bool
    ) -> DatasetManifest:
        target = self.workspace.dataset_version_dir(manifest.id, manifest.version)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and not replace:
            raise ConflictError(f"Dataset already exists: {manifest.id}@{manifest.version}. Use replace=True to overwrite.")
        temporary = Path(tempfile.mkdtemp(prefix=".import-", dir=target.parent))
        backup: Path | None = None
        try:
            if target.exists():
                self._archive_current_revision(
                    target, manifest.id, manifest.version, manifest.content_sha256
                )
            _write_canonical_dir(temporary, stored_bundle, exist_ok=True)
            if target.exists():
                backup = target.with_name(f".backup-{target.name}-{uuid.uuid4().hex}")
                target.rename(backup)
            temporary.rename(target)
            if backup and backup.exists():
                shutil.rmtree(backup)
        except BaseException:
            if temporary.exists():
                shutil.rmtree(temporary, ignore_errors=True)
            if backup and backup.exists() and not target.exists():
                backup.rename(target)
                backup = None
            raise
        finally:
            if backup and backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
        return manifest

    def import_dataset(
        self,
        source: str | Path,
        *,
        dataset_id: str | None = None,
        version: str = "1.0.0",
        name: str | None = None,
        replace: bool = False,
    ) -> DatasetManifest:
        guessed_id = dataset_id or Path(source).stem or "imported"
        bundle = load_any_dataset(source, dataset_id=guessed_id, version=version, name=name)
        return self.save(bundle, replace=replace)

    def validate(self, dataset_id: str, version: str | None = None) -> ValidationReport:
        return validate_bundle(self.load(dataset_id, version))

    def list_summaries(self) -> list[dict[str, Any]]:
        summaries: list[dict[str, Any]] = []
        if not self.workspace.datasets_dir.exists():
            return summaries
        for manifest_path in sorted(self.workspace.datasets_dir.glob("*/*/manifest.json")):
            try:
                DatasetManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
                bundle = load_canonical_dir(manifest_path.parent)
                summaries.append({"manifest": bundle.manifest.model_dump(mode="json"), "stats": dataset_stats(bundle)})
            except (OSError, ValidationError, DatasetValidationError):
                continue
        summaries.sort(key=lambda item: item["manifest"]["created_at"], reverse=True)
        return summaries

    def export(self, dataset_id: str, version: str | None, format_name: DatasetFormat, output: str | Path) -> dict[str, Any]:
        bundle = self.load(dataset_id, version)
        target = Path(output).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        files = write_export(target, bundle, format_name)
        return {
            "dataset_id": bundle.manifest.id,
            "version": bundle.manifest.version,
            "format": format_name,
            "output": str(target),
            "files": files,
        }
