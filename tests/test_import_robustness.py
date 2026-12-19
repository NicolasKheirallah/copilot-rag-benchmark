"""Malformed dataset imports must fail through DatasetValidationError, never raw parser exceptions."""

from __future__ import annotations

import csv
import io
import json
import shutil
from pathlib import Path

import pytest

from copilot_rag_benchmark.datasets import load_any_dataset, write_export
from copilot_rag_benchmark.errors import DatasetValidationError
from copilot_rag_benchmark.models import DatasetBundle
from copilot_rag_benchmark.synthetic import generate_synthetic_dataset


@pytest.fixture(scope="module")
def synthetic_bundle() -> DatasetBundle:
    return generate_synthetic_dataset(seed=1234)


def _load(path: Path) -> DatasetBundle:
    return load_any_dataset(path, dataset_id="synthetic-enterprise", version="1.0.0")


def test_json_top_level_collections_and_manifest_shapes_are_rejected(tmp_path: Path, synthetic_bundle: DatasetBundle) -> None:
    base = tmp_path / "json"
    write_export(base, synthetic_bundle, "json")
    path = base / "dataset.json"
    original = json.loads(path.read_text(encoding="utf-8"))
    for field in ("documents", "queries", "judgments"):
        for bad_value in (123, None, True, {"not": "a list"}):
            data = json.loads(json.dumps(original))
            data[field] = bad_value
            path.write_text(json.dumps(data), encoding="utf-8")
            with pytest.raises(DatasetValidationError, match="must be an array"):
                _load(path)
    for bad_manifest in ("not-an-object", [1], 12):
        data = json.loads(json.dumps(original))
        data["manifest"] = bad_manifest
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(DatasetValidationError, match="manifest must be an object"):
            _load(path)


def test_json_invalid_utf8_is_a_dataset_validation_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_bytes(b"\xff\xfe{\"documents\": []}")
    with pytest.raises(DatasetValidationError, match="Invalid dataset JSON"):
        _load(path)


def test_beir_non_object_metadata_is_rejected_not_an_attribute_error(
    tmp_path: Path, synthetic_bundle: DatasetBundle
) -> None:
    base = tmp_path / "beir"
    write_export(base, synthetic_bundle, "beir")
    for file_name in ("corpus.jsonl", "queries.jsonl"):
        path = base / file_name
        original = path.read_text(encoding="utf-8")
        rows = [json.loads(line) for line in original.splitlines() if line.strip()]
        for bad_metadata in ([1], 1, "x"):
            rows[0]["metadata"] = bad_metadata
            path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            with pytest.raises(DatasetValidationError, match="metadata must be an object"):
                _load(base)
        path.write_text(original, encoding="utf-8")


def test_beir_nonfinite_or_missing_qrel_grade_and_bad_utf8_are_validation_errors(
    tmp_path: Path, synthetic_bundle: DatasetBundle
) -> None:
    base = tmp_path / "beir"
    write_export(base, synthetic_bundle, "beir")
    qrels = next((base / "qrels").glob("*.tsv"))
    original = qrels.read_text(encoding="utf-8")
    header, first, *rest = original.splitlines()
    fieldnames = header.split("\t")
    grade_index = fieldnames.index("score")
    first_fields = first.split("\t")
    for value in ("1e309", "nan", "abc", ""):
        changed = list(first_fields)
        changed[grade_index] = value
        qrels.write_text("\n".join([header, "\t".join(changed), *rest]) + "\n", encoding="utf-8")
        with pytest.raises(DatasetValidationError):
            _load(base)
    qrels.write_bytes(b"\xff\n")
    with pytest.raises(DatasetValidationError, match="Invalid BEIR qrels"):
        _load(base)


def test_csv_non_numeric_nonfinite_or_missing_qrel_grades_are_validation_errors(
    tmp_path: Path, synthetic_bundle: DatasetBundle
) -> None:
    base = tmp_path / "csv"
    write_export(base, synthetic_bundle, "csv")
    qrels = base / "qrels.csv"
    original = qrels.read_text(encoding="utf-8")
    reader = csv.DictReader(io.StringIO(original))
    fieldnames = list(reader.fieldnames or [])
    rows = list(reader)
    for value, message in (
        ("abc", "Non-numeric relevance grade"),
        ("1e309", "Non-finite relevance grade"),
        ("nan", "Non-finite relevance grade"),
        ("", "Missing relevance grade"),
    ):
        changed = [dict(row) for row in rows]
        changed[0]["grade"] = value
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(changed)
        qrels.write_text(buffer.getvalue(), encoding="utf-8")
        with pytest.raises(DatasetValidationError, match=message):
            _load(base)
    qrels.write_text(original, encoding="utf-8")


def test_csv_invalid_utf8_is_a_dataset_validation_error(tmp_path: Path, synthetic_bundle: DatasetBundle) -> None:
    base = tmp_path / "csv"
    write_export(base, synthetic_bundle, "csv")
    (base / "documents.csv").write_bytes(b"\xff\n")
    with pytest.raises(DatasetValidationError, match="Invalid CSV documents.csv"):
        _load(base)


def test_combined_jsonl_unknown_or_non_string_record_types_are_rejected(
    tmp_path: Path, synthetic_bundle: DatasetBundle
) -> None:
    path = tmp_path / "dataset.jsonl"
    write_export(tmp_path / "jsonl", synthetic_bundle, "jsonl")
    original = (tmp_path / "jsonl" / "dataset.jsonl").read_text(encoding="utf-8")
    for bad_row in ('{"record_type": "documents", "id": "x"}', '{"record_type": 123}'):
        path.write_text(original + bad_row + "\n", encoding="utf-8")
        with pytest.raises(DatasetValidationError, match="Unsupported combined JSONL record_type"):
            _load(path)


def test_parquet_bad_qrel_grade_and_corrupt_file_are_dataset_validation_errors(
    tmp_path: Path, synthetic_bundle: DatasetBundle
) -> None:
    pyarrow = pytest.importorskip("pyarrow")
    parquet = pytest.importorskip("pyarrow.parquet")
    base = tmp_path / "parquet"
    write_export(base, synthetic_bundle, "parquet")
    mutated = tmp_path / "parquet-mutated"
    shutil.copytree(base, mutated)
    table = parquet.read_table(base / "qrels.parquet")
    grade_index = table.schema.get_field_index("grade")
    grades = [str(row["grade"]) for row in table.to_pylist()]
    grades[0] = "not-an-int"
    parquet.write_table(table.set_column(grade_index, "grade", pyarrow.array(grades)), mutated / "qrels.parquet")
    with pytest.raises(DatasetValidationError, match="Invalid Parquet qrels row"):
        _load(mutated)

    corrupt = tmp_path / "parquet-corrupt"
    shutil.copytree(base, corrupt)
    (corrupt / "documents.parquet").write_bytes(b"not a parquet file")
    with pytest.raises(DatasetValidationError, match="Invalid Parquet documents file"):
        _load(corrupt)
