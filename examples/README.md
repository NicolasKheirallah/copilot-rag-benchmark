# Examples

- [local-benchmark.toml](local-benchmark.toml) — a runnable TOML benchmark configuration using the two local reference providers on the synthetic dataset.

After `uv sync --extra dev`, initialize a workspace and run it:

```bash
uv run copilot-rag-benchmark init --demo
uv run copilot-rag-benchmark run --config examples/local-benchmark.toml --json
```

The config file does not carry credentials. A selected Microsoft provider in `live` mode needs the documented delegated token environment variable or the optional OS keychain; `fixture` mode additionally requires a `fixture_path` in that provider's `settings` table, pointing to a local JSON file mapping query IDs to raw responses shaped like the provider payload.

Fixture mode still enforces the filter contract: every selected query whose canonical filter a provider cannot express blocks the run. On the shipped synthetic demo, restrict a fixture config to an unfiltered query, for example:

```toml
dataset = "synthetic-enterprise"
dataset_version = "1.0.0"
query_ids = ["q-procurement-current"]
k = 5

[[providers]]
provider = "copilot-retrieval"
id = "copilot-fixture"
execution_mode = "fixture"

[providers.settings]
fixture_path = "fixtures/copilot.json"
```

The other Microsoft provider fixture containers use the same selected query key and the response shapes below. A fixture run reports the query's ACL limitation and withholds rankings; it is adapter validation, not live evidence.

## Fixture shape cheat-sheet (adapter validation only)

No fixture is live evidence. Captured fixtures can contain tenant excerpts and sensitivity labels; keep them local and sanitized. A fixture run always:

- records `execution_mode = "fixture"` in its provider response diagnostics;
- records API-call usage as unobserved and cost as unknown;
- withholds provider rankings via the comparability gate;
- adds fixture warnings to reports/limitations.

Minimal Copilot Retrieval fixture (`{"<query-id>": <response>}`):

```json
{
  "q-example": {
    "retrievalHits": [
      {
        "webUrl": "https://contoso.sharepoint.com/sites/example/file.docx",
        "resourceMetadata": { "title": "Example document" },
        "extracts": [
          { "text": "Example passage text.", "relevanceScore": 0.82 }
        ]
      }
    ]
  }
}
```

Minimal Graph Search fixture:

```json
{
  "q-example": {
    "value": [
      {
        "hitsContainers": [
          {
            "total": 1,
            "moreResultsAvailable": false,
            "hits": [
              {
                "hitId": "hit-1",
                "rank": 1,
                "summary": "Example summary.",
                "resource": {
                  "id": "item-1",
                  "name": "file.docx",
                  "webUrl": "https://contoso.sharepoint.com/sites/example/file.docx"
                }
              }
            ]
          }
        ]
      }
    ]
  }
}
```

Minimal Work IQ `retrieve` tool result fixture:

```json
{
  "q-example": {
    "isError": false,
    "structuredContent": {
      "application/vnd.ms-workiq.retrieval": {
        "stoppedReason": "completed",
        "results": [
          {
            "id": "result-1",
            "webUrl": "https://contoso.sharepoint.com/sites/example/file.docx",
            "markdown": "Grounded passage text.",
            "resourceMetadata": { "title": "Example document" }
          }
        ]
      }
    }
  }
}
```

Exact adapter validation, ordering/score policy, and official documentation links are in [API_CAPABILITIES.md](../API_CAPABILITIES.md) and [docs/research/API_CAPABILITIES.md](../docs/research/API_CAPABILITIES.md). Examples here are illustrative, not a live contract.

## Answer-artifact example (experimental deterministic evaluation)

[answer-artifacts.example.json](answer-artifacts.example.json) is an illustrative answer-artifact document for the synthetic query `q-procurement-current`. It contains one answered artifact with two claims and citations to `hit_rank` 1. The answer production identity is caller-supplied metadata and is not verified.

After a completed local retrieval run (for example one created by [local-benchmark.toml](local-benchmark.toml)), evaluate the artifact against that run's recorded in-context evidence:

```bash
uv run copilot-rag-benchmark answers evaluate \
  --run <run-id> --provider local-bm25 \
  --answers examples/answer-artifacts.example.json \
  --allow-partial --json
```

The example supplies only one query, so `--allow-partial` is required for a 27-query synthetic run and the output records the 26 missing answer ids. `hit_rank` identifies a position in the selected provider's recorded top-K hits for that run, not a stable document id; the quote is example text and may not occur in your run's top hit. The evaluator reports citation in-context/relevance rates, claim citation coverage, optional normalized quote containment, and lexical reference-answer overlap. It is not semantic groundedness, faithfulness, answer relevance, or an LLM-judge score. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md).
