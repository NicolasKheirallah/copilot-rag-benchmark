"""Offline-pinned optional sentence-transformers adapter contract (fake model module)."""

from __future__ import annotations

import sys
import types

import pytest

from copilot_rag_benchmark.errors import ProviderError
from copilot_rag_benchmark.providers.local_rag import SentenceTransformerEmbedder


def test_local_model_path_hashes_tree_and_forces_offline_loading(tmp_path, monkeypatch) -> None:
    model_dir = tmp_path / "weights"
    (model_dir / "sub").mkdir(parents=True)
    (model_dir / "config.json").write_text('{"hidden_size": 2}', encoding="utf-8")
    (model_dir / "sub" / "weights.bin").write_bytes(b"weights")
    calls = []

    class FakeModel:
        def __init__(self, target, **kwargs):
            calls.append((target, kwargs))

        def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
            assert normalize_embeddings is True and show_progress_bar is False
            return [[float(len(text)), 1.0] for text in texts]

    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(SentenceTransformer=FakeModel))
    unpinned = SentenceTransformerEmbedder("org/model", model_path=str(model_dir))
    digest = unpinned.model_digest
    assert digest is not None and len(digest) == 64
    assert calls[-1] == (str(model_dir.resolve()), {"local_files_only": True})
    assert unpinned.encode(["a", "longer"]) == [[1.0, 1.0], [6.0, 1.0]]
    pinned = SentenceTransformerEmbedder("org/model", model_path=str(model_dir), expected_sha256=digest)
    assert pinned.model_digest == digest
    (model_dir / "config.json").write_text('{"hidden_size": 3}', encoding="utf-8")
    with pytest.raises(ProviderError, match="digest mismatch") as mismatch:
        SentenceTransformerEmbedder("org/model", model_path=str(model_dir), expected_sha256=digest)
    assert mismatch.value.code == "EMBEDDING_DIGEST_MISMATCH"
    with pytest.raises(ProviderError, match="requires embedding_model_path") as missing:
        SentenceTransformerEmbedder("org/model", expected_sha256=digest)
    assert missing.value.code == "EMBEDDING_CONFIG_INVALID"
    with pytest.raises(ProviderError, match="not a directory"):
        SentenceTransformerEmbedder("org/model", model_path=str(tmp_path / "absent"))
