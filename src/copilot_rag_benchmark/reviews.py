"""Append-only human review queue for generated questions and relevance judgments."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import ValidationError

from .datasets import content_sha256
from .errors import ConfigError, NotFoundError
from .models import (
    AnnotationReview,
    DatasetBundle,
    Query,
    RelevanceJudgment,
)
from .store import RunStore
from .util import new_id


def _payload_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _targets(bundle: DatasetBundle) -> dict[tuple[str, str, str | None], dict[str, Any]]:
    targets: dict[tuple[str, str, str | None], dict[str, Any]] = {}
    for query in bundle.queries:
        payload = query.model_dump(mode="json")
        targets[("query", query.id, None)] = payload
    for judgment in bundle.judgments:
        key = ("judgment", judgment.query_id, judgment.document_id)
        if key in targets:
            continue
        targets[key] = judgment.model_dump(mode="json")
    return targets


def review_history(store: RunStore, bundle: DatasetBundle) -> list[AnnotationReview]:
    return store.list_annotation_reviews(bundle.manifest.id, bundle.manifest.version)


def build_review_queue(
    store: RunStore,
    bundle: DatasetBundle,
    *,
    include_resolved: bool = False,
) -> dict[str, Any]:
    """Combine current targets with the latest valid human decision for each."""

    current_sha = content_sha256(bundle)
    latest: dict[tuple[str, str, str | None], AnnotationReview] = {}
    for review in review_history(store, bundle):
        if review.dataset_sha256 != current_sha:
            continue
        key = (review.target_type, review.query_id, review.document_id)
        targets = _targets(bundle)
        current = targets.get(key)
        if current is None or review.target_sha256 != _payload_sha256(current):
            continue
        previous = latest.get(key)
        if previous is None or (review.created_at, review.id) >= (
            previous.created_at,
            previous.id,
        ):
            latest[key] = review
    pending: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []
    for (target_type, query_id, document_id), payload in _targets(bundle).items():
        target_sha = _payload_sha256(payload)
        decision = latest.get((target_type, query_id, document_id))
        row = {
            "target_type": target_type,
            "query_id": query_id,
            "document_id": document_id,
            "target_sha256": target_sha,
            "status": (
                "pending"
                if decision is None
                else "rejected"
                if decision.action == "reject"
                else "accepted"
                if decision.action == "accept"
                else "edited"
            ),
            "current": payload,
            "latest_review": decision.model_dump(mode="json") if decision else None,
        }
        if decision is None:
            pending.append(row)
        elif include_resolved:
            resolved.append(row)
    return {
        "ok": True,
        "dataset_id": bundle.manifest.id,
        "version": bundle.manifest.version,
        "dataset_sha256": current_sha,
        "pending": pending,
        "resolved": resolved,
        "counts": {
            "targets": len(pending) + len(resolved)
            if include_resolved
            else len(pending) + len(latest),
            "pending": len(pending),
            "resolved": len(latest),
            "rejected": sum(1 for item in latest.values() if item.action == "reject"),
        },
        "note": "Decisions are an append-only review record over this exact dataset content and target hash; editing a query or judgment records a proposed corrected payload but does not mutate the immutable stored dataset version.",
    }


def record_annotation_review(
    store: RunStore,
    bundle: DatasetBundle,
    *,
    target_type: str,
    query_id: str,
    document_id: str | None,
    action: str,
    reviewer: str,
    note: str = "",
    after: dict[str, Any] | None = None,
) -> AnnotationReview:
    targets = _targets(bundle)
    clean_reviewer = reviewer.strip()
    clean_note = note.strip()
    if target_type not in {"query", "judgment"}:
        raise ConfigError("target_type must be 'query' or 'judgment'.")
    if action not in {"accept", "edit", "reject"}:
        raise ConfigError("action must be 'accept', 'edit' or 'reject'.")
    if not clean_reviewer:
        raise ConfigError("reviewer must be non-empty.")
    if len(clean_reviewer) > 128 or len(clean_note) > 4000:
        raise ConfigError("reviewer or note exceeds its length limit.")
    if action in {"edit", "reject"} and not clean_note:
        raise ConfigError("edit and reject actions require a rationale note.")
    if after is not None and action != "edit":
        raise ConfigError("after is only allowed for edit actions.")
    if target_type == "judgment" and not document_id:
        raise ConfigError("A judgment review requires document_id.")
    if target_type == "query" and document_id is not None:
        raise ConfigError("A query review must not supply document_id.")
    key = (
        target_type,
        query_id,
        document_id if target_type == "judgment" else None,
    )
    before = targets.get(key)
    if before is None:
        raise NotFoundError(
            f"Review target not found: {target_type} query='{query_id}'"
            + (f" document='{document_id}'" if document_id else "")
        )
    after_payload: dict[str, Any] | None = None
    if action == "edit":
        if not isinstance(after, dict) or not after:
            raise ConfigError("An edit review requires a non-empty after object.")
        immutable = {"id", "query_id", "document_id"}
        if any(field in after and after[field] != before.get(field) for field in immutable):
            raise ConfigError("Edits cannot change the target identity fields.")
        merged = {**before, **after}
        try:
            if target_type == "query":
                if isinstance(merged.get("text"), str) and not merged["text"].strip():
                    raise ConfigError("Edited query text must not be blank.")
                after_payload = Query.model_validate(merged).model_dump(mode="json")
            else:
                after_payload = RelevanceJudgment.model_validate(merged).model_dump(mode="json")
        except ValidationError as exc:
            raise ConfigError(f"Edited payload is invalid: {exc.errors()[0].get('msg', 'invalid record')}") from exc
    review = AnnotationReview(
        id=new_id("rev"),
        dataset_id=bundle.manifest.id,
        dataset_version=bundle.manifest.version,
        dataset_sha256=content_sha256(bundle),
        target_type=target_type,
        query_id=query_id,
        document_id=document_id if target_type == "judgment" else None,
        target_sha256=_payload_sha256(before),
        action=action,
        reviewer=clean_reviewer,
        note=clean_note,
        before=before,
        after=after_payload,
    )
    return store.create_annotation_review(review)
