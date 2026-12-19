# Report export load probe — 2026-12-19

Local isolated temporary-workspace measurement (macOS 27.0.1 arm64, Python 3.11.15). A synthetic fixture duplicated 27 generator queries/labels 20× (540 query ids) with 2 local providers, 52 documents, k=5, bootstrap_samples=10, concurrency=4. Duplicated query ids/labels are a stress fixture only, not semantic evidence.

- 1,080 completed items; benchmark 0.85 s; detail build with query hits and threshold sensitivity 0.41 s.
- JSON report: 18,707,901 bytes (17.84 MiB), render 0.252 s.
- Markdown report: 119,195 bytes (0.11 MiB), render 0.281 s.
- HTML report: 198,891 bytes (0.19 MiB), render 0.002 s.
- Whole-process peak RSS 250.8 MiB (includes benchmark, detail and reports; not an isolated report memory figure).

The JSON export stayed below the 64 MiB HTTP guard. This is a single-machine engineering probe only, not a production-scale/load guarantee; report rendering is still whole-string/in-memory and no streaming export was implemented. RAG-STORE-008 remains Partial.
