"""Dataset contracts, validation, persistence, and portable round-trips."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from copilot_rag_benchmark.datasets import (
    DatasetStore,
    content_sha256,
    dataset_stats,
    load_any_dataset,
    validate_bundle,
    write_export,
)
from copilot_rag_benchmark.errors import ConflictError, DatasetValidationError, NotFoundError
from copilot_rag_benchmark.models import (
    AccessContext,
    DatasetBundle,
    DatasetDatasheet,
    DatasetManifest,
    Document,
    Query,
    RelevanceJudgment,
    SupportingEvidence,
)
from copilot_rag_benchmark.synthetic import generate_synthetic_dataset
from copilot_rag_benchmark.workspace import Workspace


def test_synthetic_dataset_is_deterministic_and_explicitly_synthetic() -> None:
    first = generate_synthetic_dataset(seed=20260717)
    repeated = generate_synthetic_dataset(seed=20260717)
    different_seed = generate_synthetic_dataset(seed=1234)
    assert content_sha256(first) == content_sha256(repeated)
    assert content_sha256(first) != content_sha256(different_seed)
    assert first.documents == repeated.documents
    assert first.queries == repeated.queries
    assert first.judgments == repeated.judgments
    assert len(first.documents) == 52
    assert len(first.queries) == 27
    assert len(first.judgments) == 99
    assert first.manifest.synthetic is True
    stats = dataset_stats(first)
    assert stats["synthetic"] is True
    assert stats["queries"] == 27
    assert stats["multi_hop_queries"] >= 1
    assert stats["has_filters"] >= 1
    assert stats["has_acl"] is True
    assert stats["positive_judgments"] < stats["judgments"]
    for category in ("policy", "temporal-trap", "multilingual", "conflicting-evidence", "permission"):
        assert category in stats["categories"]
    report = validate_bundle(first)
    assert report.valid is True
    assert report.issue_counts["error"] == 0
    assert any(issue.code == "SYNTHETIC_DATA" and issue.severity == "info" for issue in report.issues)
    # Every query carries an access context and all positive qrels respect it.
    assert all(query.access_context is not None for query in first.queries)
    assert {query.language for query in first.queries} >= {"en", "es", "sv"}


def test_validation_reports_duplicate_ids_and_unknown_qrels() -> None:
    bundle = generate_synthetic_dataset(seed=1234)
    broken = bundle.model_copy(
        update={
            "documents": [*bundle.documents, bundle.documents[0]],
            "queries": [*bundle.queries, bundle.queries[0]],
            "judgments": [
                *bundle.judgments,
                RelevanceJudgment(query_id=bundle.queries[0].id, document_id="ghost", grade=1),
                RelevanceJudgment(query_id="missing-query", document_id=bundle.documents[0].id, grade=1),
            ],
        }
    )
    report = validate_bundle(broken)
    codes = {issue.code for issue in report.issues}
    assert report.valid is False
    assert {"DUPLICATE_DOCUMENT_ID", "DUPLICATE_QUERY_ID", "QREL_UNKNOWN_DOCUMENT", "QREL_UNKNOWN_QUERY"} <= codes
    assert report.issue_counts["error"] >= 4


def _tiny_bundle(*, allowed: list[str] | None, query_access: AccessContext | None) -> DatasetBundle:
    return DatasetBundle(
        manifest=DatasetManifest(id="tiny", version="1.0.0", name="Tiny"),
        documents=[Document(id="secret", title="Secret", text="Restricted policy text", allowed_principals=allowed)],
        queries=[
            Query(
                id="q",
                text="What is the restricted policy?",
                expected_answer="The restricted policy applies.",
                access_context=query_access,
            )
        ],
        judgments=[RelevanceJudgment(query_id="q", document_id="secret", grade=1)],
    )


def test_acl_qrel_consistency_is_validated() -> None:
    alice = AccessContext(principal="alice", groups=["group:all"])
    bob = AccessContext(principal="bob")
    inaccessible = validate_bundle(_tiny_bundle(allowed=["bob"], query_access=alice))
    assert inaccessible.valid is False
    assert any(issue.code == "QREL_NOT_ACCESSIBLE" for issue in inaccessible.issues)
    no_context = validate_bundle(_tiny_bundle(allowed=["alice"], query_access=None))
    assert no_context.valid is True
    assert any(issue.code == "ACL_QUERY_WITHOUT_CONTEXT" and issue.severity == "warning" for issue in no_context.issues)
    accessible = validate_bundle(_tiny_bundle(allowed=["alice"], query_access=alice))
    assert accessible.valid is True
    assert any(issue.code == "SYNTHETIC_DATA" for issue in accessible.issues) is False
    positive = validate_bundle(_tiny_bundle(allowed=["alice"], query_access=bob))
    assert positive.valid is False


def test_validation_warns_about_unjudged_query_and_empty_collections() -> None:
    bundle = generate_synthetic_dataset(seed=1234).model_copy(update={"judgments": []})
    report = validate_bundle(bundle)
    assert report.valid is False
    assert any(issue.code == "EMPTY_QRELS" for issue in report.issues)
    assert sum(1 for issue in report.issues if issue.code == "QUERY_WITHOUT_RELEVANT_DOCUMENTS") == 27


@pytest.mark.parametrize("format_name", ["json", "jsonl", "beir", "csv", "parquet"])
def test_all_export_formats_round_trip_counts_and_qrels(tmp_path: Path, format_name: str) -> None:
    source = generate_synthetic_dataset(seed=1234)
    output = tmp_path / format_name
    write_export(output, source, format_name)  # type: ignore[arg-type]
    if format_name == "json":
        loaded = load_any_dataset(output / "dataset.json", dataset_id="synthetic-enterprise", version="1.0.0")
    elif format_name == "jsonl":
        loaded = load_any_dataset(output / "dataset.jsonl", dataset_id="synthetic-enterprise", version="1.0.0")
    else:
        loaded = load_any_dataset(output, dataset_id="synthetic-enterprise", version="1.0.0")
    assert [doc.id for doc in loaded.documents] == [doc.id for doc in source.documents]
    assert [query.id for query in loaded.queries] == [query.id for query in source.queries]
    assert {(item.query_id, item.document_id, item.grade) for item in loaded.judgments} == {
        (item.query_id, item.document_id, item.grade) for item in source.judgments
    }
    assert validate_bundle(loaded).valid is True
    assert len(loaded.documents) == 52
    # Canonical JSON/JSONL retain all structured fields; BEIR intentionally
    # drops metadata, so only those two promise a content-hash round-trip here.
    if format_name in {"json", "jsonl"}:
        assert content_sha256(loaded) == content_sha256(source)
        assert loaded.manifest.synthetic is True


def test_store_roundtrip_checksum_and_conflict(workspace: Workspace, bundle: DatasetBundle) -> None:
    store = DatasetStore(workspace)
    manifest = store.resolve_manifest("synthetic-enterprise", "1.0.0")
    assert manifest.content_sha256 == content_sha256(bundle)
    assert manifest.languages == ["en", "es", "sv"]
    loaded = store.load("synthetic-enterprise", "1.0.0")
    assert loaded.queries == bundle.queries
    with pytest.raises(ConflictError):
        store.save(bundle)
    summaries = store.list_summaries()
    assert len(summaries) == 1
    assert summaries[0]["stats"]["documents"] == 52
    assert store.validate("synthetic-enterprise").valid is True


def test_replace_archives_immutable_dataset_revisions(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "history")
    workspace.initialize()
    store = DatasetStore(workspace)
    first = generate_synthetic_dataset(seed=111)
    second = generate_synthetic_dataset(seed=222)
    third = generate_synthetic_dataset(seed=333)
    assert len({content_sha256(item) for item in (first, second, third)}) == 3

    store.save(first)
    first_digest = store.resolve_manifest("synthetic-enterprise").content_sha256
    store.save(second, replace=True)
    second_digest = store.resolve_manifest("synthetic-enterprise").content_sha256
    assert first_digest != second_digest
    history = store.list_history("synthetic-enterprise", "1.0.0")
    assert [item.content_sha256 for item in history] == [first_digest]
    restored = store.load_history("synthetic-enterprise", "1.0.0", first_digest or "")
    assert content_sha256(restored) == first_digest
    assert store.load("synthetic-enterprise").documents == second.documents

    store.save(third, replace=True)
    history = store.list_history("synthetic-enterprise", "1.0.0")
    assert {item.content_sha256 for item in history} == {first_digest, second_digest}
    assert len(store.list_summaries()) == 1

    # Replacing with identical content must not duplicate a retained revision.
    store.save(third, replace=True)
    assert len(store.list_history("synthetic-enterprise", "1.0.0")) == 2
    with pytest.raises(NotFoundError):
        store.load_history("synthetic-enterprise", "1.0.0", "0" * 64)
    with pytest.raises(NotFoundError):
        store.load_history("../escape", "1.0.0", first_digest or "")
    with pytest.raises(NotFoundError):
        store.list_history("synthetic-enterprise", "../../etc")


def test_tampered_archived_revision_is_rejected(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "history-tamper")
    workspace.initialize()
    store = DatasetStore(workspace)
    first = generate_synthetic_dataset(seed=444)
    store.save(first)
    digest = store.resolve_manifest("synthetic-enterprise").content_sha256 or ""
    store.save(generate_synthetic_dataset(seed=555), replace=True)
    archived = workspace.datasets_dir / ".history" / "synthetic-enterprise" / "1.0.0" / digest
    queries_path = archived / "queries.jsonl"
    rows = [json.loads(line) for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows[0]["text"] = rows[0]["text"] + " tampered"
    queries_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    with pytest.raises(DatasetValidationError, match="checksum"):
        store.load_history("synthetic-enterprise", "1.0.0", digest)


def test_jsonl_import_honors_identity_and_combined_export_dirs_autodetect(tmp_path: Path) -> None:
    rows = [
        {"record_type": "document", "id": "d0", "text": "travel expense policy"},
        {"record_type": "query", "id": "q0", "text": "travel expense"},
        {"record_type": "judgment", "query_id": "q0", "document_id": "d0", "grade": 1},
    ]
    source = tmp_path / "custom.jsonl"
    source.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    imported = load_any_dataset(
        source, dataset_id="my-corpus", version="2.3.0", name="My Corpus"
    )
    assert imported.manifest.id == "my-corpus"
    assert imported.manifest.version == "2.3.0"
    assert imported.manifest.name == "My Corpus"

    bundle = generate_synthetic_dataset(seed=1234)
    for format_name in ("json", "jsonl"):
        output = tmp_path / f"export-{format_name}"
        write_export(output, bundle, format_name)  # type: ignore[arg-type]
        loaded = load_any_dataset(
            output, dataset_id="synthetic-enterprise", version="1.0.0"
        )
        assert loaded.manifest.id == bundle.manifest.id
        assert loaded.manifest.version == bundle.manifest.version
        assert content_sha256(loaded) == content_sha256(bundle)


def test_store_rejects_path_traversal_and_tampered_checksums(tmp_path: Path, bundle: DatasetBundle) -> None:
    workspace = Workspace(tmp_path / "checked")
    workspace.initialize()
    store = DatasetStore(workspace)
    store.save(bundle)
    for bad_id in ("../escape", "..", "a/b", "%2e%2e"):
        with pytest.raises(NotFoundError):
            store.load(bad_id)
    with pytest.raises(NotFoundError):
        store.load("synthetic-enterprise", "../../etc")
    queries_path = workspace.dataset_version_dir("synthetic-enterprise", "1.0.0") / "queries.jsonl"
    rows = [json.loads(line) for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows[0]["text"] = rows[0]["text"] + " tampered"
    queries_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    with pytest.raises(DatasetValidationError, match="checksum"):
        store.load("synthetic-enterprise", "1.0.0")


def test_import_dataset_rejects_unknown_source_and_bad_directory(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "imports")
    workspace.initialize()
    store = DatasetStore(workspace)
    with pytest.raises(NotFoundError):
        store.import_dataset(tmp_path / "missing.json", dataset_id="nothing")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(DatasetValidationError):
        store.import_dataset(empty, dataset_id="nothing")
    bad = tmp_path / "bad.json"
    bad.write_text('{"manifest": "not a dataset"}', encoding="utf-8")
    with pytest.raises(DatasetValidationError):
        store.import_dataset(bad, dataset_id="bad")


def test_validation_reports_conflicting_and_duplicate_qrels() -> None:
    bundle = generate_synthetic_dataset(seed=1234)
    qid = bundle.queries[0].id
    did = bundle.judgments[0].document_id
    conflicting = bundle.model_copy(
        update={
            "judgments": [
                *bundle.judgments,
                RelevanceJudgment(query_id=qid, document_id=did, grade=1),
            ]
        }
    )
    # If the first judgment already has grade 1, craft a genuinely conflicting pair.
    if bundle.judgments[0].grade == 1:
        conflicting = bundle.model_copy(
            update={
                "judgments": [
                    *bundle.judgments,
                    RelevanceJudgment(query_id=qid, document_id=did, grade=0),
                ]
            }
        )
    report = validate_bundle(conflicting)
    codes = {issue.code for issue in report.issues}
    assert "QREL_CONFLICTING_GRADE" in codes


def test_default_manifest_patterns_reject_unsafe_identifiers() -> None:
    with pytest.raises(ValueError):
        DatasetManifest(id="../bad", version="1.0.0", name="Bad")
    with pytest.raises(ValueError):
        DatasetManifest(id="ok", version="../../bad", name="Bad")


def test_optional_datasheet_contract_validates_sections_and_license_and_keeps_legacy_manifests() -> None:
    legacy = DatasetManifest(id="legacy", version="1.0.0", name="Legacy dataset")
    assert legacy.datasheet is None
    values = {
        "collection": "Collected from approved synthetic templates, seed 42.",
        "consent": "Synthetic fixture; no real user data or personal information.",
        "annotation_protocol": "Relevance labels generated from explicit document ground truth.",
        "limitations": ["Synthetic evidence only; not enterprise quality evidence."],
        "license": legacy.license,
    }
    manifest = DatasetManifest(id="documented", version="1.0.0", name="Documented dataset", metadata={"datasheet": values})
    assert isinstance(manifest.datasheet, DatasetDatasheet)
    assert manifest.datasheet.annotation_protocol == values["annotation_protocol"]
    with pytest.raises(ValueError, match="datasheet.license must match"):
        DatasetManifest(id="bad-license", version="1.0.0", name="Bad", metadata={"datasheet": {**values, "license": "MIT"}})
    with pytest.raises(ValueError, match="Field required"):
        DatasetManifest(id="bad-section", version="1.0.0", name="Bad", metadata={"datasheet": {"collection": "only collection"}})
    with pytest.raises(ValueError):
        DatasetManifest(id="bad-extra", version="1.0.0", name="Bad", metadata={"datasheet": {**values, "unknown": True}})


def test_synthetic_dataset_manifest_includes_structured_datasheet() -> None:
    manifest = generate_synthetic_dataset(seed=20260717).manifest
    datasheet = manifest.datasheet
    assert datasheet is not None
    assert datasheet.license == manifest.license == "MIT"
    assert "no external or user data collected" in datasheet.collection
    assert "human annotation" in datasheet.annotation_protocol
    assert datasheet.limitations and "Synthetic benchmark" in datasheet.limitations[0]
    assert dataset_stats(generate_synthetic_dataset(seed=20260717))["datasheet_present"] is True
    legacy = DatasetManifest(id="legacy", version="1.0.0", name="Legacy")
    assert dataset_stats(DatasetBundle(manifest=legacy, documents=[], queries=[], judgments=[]))["datasheet_present"] is False


def test_advanced_synthetic_profile_adds_adversarial_unanswerable_and_counterfactual_scenarios_without_changing_default() -> None:
    default = generate_synthetic_dataset(seed=20260717)
    assert (len(default.documents), len(default.queries), len(default.judgments)) == (52, 27, 99)
    advanced = generate_synthetic_dataset(seed=20260717, include_advanced=True)
    assert (len(advanced.documents), len(advanced.queries), len(advanced.judgments)) == (57, 32, 111)
    assert advanced.manifest.metadata["include_advanced"] is True
    assert default.manifest.metadata["include_advanced"] is False
    assert content_sha256(default) != content_sha256(advanced)
    assert content_sha256(generate_synthetic_dataset(seed=20260717, include_advanced=True)) == content_sha256(advanced)
    categories = {query.category for query in advanced.queries}
    assert {"adversarial-injection", "effective-date", "unanswerable", "counterfactual-pair"} <= categories
    unanswerable = next(query for query in advanced.queries if query.id == "q-advanced-unanswerable-mars")
    assert unanswerable.expected_answer is None
    assert advanced.judgments and not any(
        judgment.query_id == unanswerable.id and judgment.grade > 0 for judgment in advanced.judgments
    )
    injection = next(query for query in advanced.queries if query.category == "adversarial-injection")
    assert injection.expected_answer and injection.supporting_evidence
    assert injection.metadata["adversarial"] is True
    report = validate_bundle(advanced)
    assert report.valid is True
    assert any(
        issue.code == "QUERY_WITHOUT_RELEVANT_DOCUMENTS" and issue.record_id == unanswerable.id
        for issue in report.issues
    )


def test_validation_warns_on_normalized_duplicate_text_and_query_title_overlap() -> None:
    bundle = DatasetBundle(
        manifest=DatasetManifest(id="ambiguity", version="1.0.0", name="Ambiguity checks"),
        documents=[
            Document(id="d1", title="Employee Expense Policy Overview", text="Expense policy text."),
            Document(id="d2", title="Other", text=" expense POLICY text. "),
        ],
        queries=[
            Query(id="q1", text="Employee Expense Policy Overview"),
            Query(id="q2", text="employee expense policy overview"),
            Query(id="q3", text="What is the training completion rule?"),
        ],
        judgments=[
            RelevanceJudgment(query_id="q1", document_id="d1", grade=1),
            RelevanceJudgment(query_id="q2", document_id="d1", grade=1),
            RelevanceJudgment(query_id="q3", document_id="d1", grade=1),
        ],
    )
    report = validate_bundle(bundle)
    assert report.valid is True
    by_code: dict[str, list] = {}
    for issue in report.issues:
        by_code.setdefault(issue.code, []).append(issue)
    assert {issue.severity for issue in by_code["DUPLICATE_DOCUMENT_TEXT"]} == {"warning"}
    assert by_code["DUPLICATE_DOCUMENT_TEXT"][0].record_id == "d2"
    assert {issue.severity for issue in by_code["DUPLICATE_QUERY_TEXT"]} == {"warning"}
    assert any(issue.record_id == "q2" for issue in by_code["DUPLICATE_QUERY_TEXT"])
    assert any(issue.record_id == "q1" for issue in by_code["AMBIGUOUS_QUERY_TITLE_MATCH"])
    assert "d1" in by_code["AMBIGUOUS_QUERY_TITLE_MATCH"][0].message


def test_validation_reports_evidence_lineage_language_title_and_judgment_coverage_diagnostics() -> None:
    bundle = DatasetBundle(
        manifest=DatasetManifest(
            id="diagnostics", version="1.0.0", name="Diagnostics", languages=["en"]
        ),
        documents=[
            Document(id="d1", title="Travel Policy", text="Travel policy text.", language="en"),
            Document(id="d2", title="travel policy", text="Another document.", language="fr"),
            Document(
                id="d3",
                title="Restricted",
                text="Restricted text.",
                language="en",
                allowed_principals=["group:hr"],
            ),
        ],
        queries=[
            Query(
                id="q1",
                text="travel rule",
                language="en",
                expected_answer="Use economy travel.",
                access_context=AccessContext(principal="alice"),
                supporting_evidence=[
                    SupportingEvidence(document_id="missing", passage="travel"),
                    SupportingEvidence(document_id="d3", passage="restricted"),
                    SupportingEvidence(document_id="d3", passage="again"),
                ],
            ),
            Query(
                id="q2",
                text="unanswered query",
                language="de",
                expected_answer="This has no positive judgment.",
            ),
        ],
        judgments=[RelevanceJudgment(query_id="q1", document_id="d1", grade=1)],
    )
    report = validate_bundle(bundle)
    assert report.valid is False
    by_code: dict[str, list] = {}
    for issue in report.issues:
        by_code.setdefault(issue.code, []).append(issue)
    assert {issue.record_id for issue in by_code["SUPPORTING_EVIDENCE_NOT_ACCESSIBLE"]} == {"q1"}
    assert {issue.record_id for issue in by_code["SUPPORTING_EVIDENCE_DUPLICATE_DOCUMENT"]} == {"q1"}
    assert {issue.record_id for issue in by_code["SUPPORTING_EVIDENCE_UNKNOWN_DOCUMENT"]} == {"q1"}
    assert {issue.record_id for issue in by_code["LANGUAGE_NOT_DECLARED"]} == {"d2", "q2"}
    assert {issue.record_id for issue in by_code["DUPLICATE_DOCUMENT_TITLE"]} == {"d2"}
    assert {issue.record_id for issue in by_code["EXPECTED_ANSWER_WITHOUT_POSITIVE_QREL"]} == {"q2"}
    assert by_code["UNJUDGED_DOCUMENTS"][0].severity == "info"
    assert any("2 document(s)" in issue.message for issue in by_code["UNJUDGED_DOCUMENTS"])
    assert by_code["BINARY_ONLY_JUDGMENTS"][0].severity == "info"
