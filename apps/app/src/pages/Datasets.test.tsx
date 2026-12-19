import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import type { DatasetDetail, DatasetImportResult, QueryRecord, SyntheticDatasetGenerationResult } from "../api/types";
import { makeDatasetSummary } from "../test/fixtures";
import { DatasetDetailPage, DatasetsPage } from "./Datasets";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      datasets: vi.fn(),
      dataset: vi.fn(),
      datasetHistory: vi.fn().mockResolvedValue({
        ok: true,
        dataset_id: "",
        version: "",
        current_sha256: null,
        revisions: [],
      }),
      datasetRevisionExportText: vi.fn(),
      importDataset: vi.fn(),
      generateSyntheticDataset: vi.fn(),
      datasetExportText: vi.fn(),
    },
  };
});

function syntheticResult(overrides: Partial<SyntheticDatasetGenerationResult> = {}): SyntheticDatasetGenerationResult {
  return {
    ok: true,
    dataset: "synthetic-ui-test@1.0.1",
    dataset_id: "synthetic-ui-test",
    version: "1.0.1",
    name: "Synthetic UI Generated Suite",
    synthetic: true,
    seed: 1234,
    documents: 52,
    queries: 27,
    judgments: 99,
    content_sha256: "a".repeat(64),
    replaced: false,
    warning: "Synthetic data is not evidence of real enterprise or vendor performance.",
    ...overrides,
  };
}

function renderDatasets() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/datasets"]}>
        <DatasetsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("DatasetsPage synthetic generation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("validates fields, shows pending state and adds the generated dataset to the inventory", async () => {
    let generated = false;
    vi.mocked(api.datasets).mockImplementation(async () => ({
      ok: true,
      datasets: generated
        ? [
            makeDatasetSummary({
              id: "synthetic-ui-test",
              version: "1.0.1",
              name: "Synthetic UI Generated Suite",
            }),
          ]
        : [],
    }));
    let resolveGeneration: (value: SyntheticDatasetGenerationResult) => void = () => undefined;
    vi.mocked(api.generateSyntheticDataset).mockReturnValue(
      new Promise<SyntheticDatasetGenerationResult>((resolve) => {
        resolveGeneration = resolve;
      }),
    );
    renderDatasets();
    const user = userEvent.setup();
    await screen.findByText("No datasets in this workspace");
    const datasetId = screen.getByLabelText("Dataset ID");
    await user.clear(datasetId);
    await user.type(datasetId, "bad id");
    const generate = screen.getByRole("button", { name: "Generate synthetic dataset" });
    expect(generate).toBeDisabled();
    expect(screen.getByText(/Use a valid dataset ID, version and an integer seed/)).toBeInTheDocument();
    await user.clear(datasetId);
    await user.type(datasetId, "synthetic-ui-test");
    await user.clear(screen.getByLabelText("Dataset version"));
    await user.type(screen.getByLabelText("Dataset version"), "1.0.1");
    await user.clear(screen.getByLabelText("Generator seed"));
    await user.type(screen.getByLabelText("Generator seed"), "1234");
    await waitFor(() => expect(generate).toBeEnabled());
    await user.click(generate);
    await waitFor(() =>
      expect(api.generateSyntheticDataset).toHaveBeenCalledWith(
        { seed: 1234, dataset_id: "synthetic-ui-test", version: "1.0.1", replace: false },
      ),
    );
    expect(screen.getByRole("button", { name: "Generating synthetic dataset…" })).toBeDisabled();
    generated = true;
    resolveGeneration(syntheticResult());
    expect(await screen.findByText("Synthetic dataset generated")).toBeInTheDocument();
    expect(screen.getByText(/52 documents, 27 queries, 99 judgments/)).toBeInTheDocument();
    expect(await screen.findByText("Synthetic UI Generated Suite")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open generated dataset" })).toBeInTheDocument();
  });

  it("requires explicit replace after an API conflict and sends replace=true on retry", async () => {
    vi.mocked(api.datasets).mockResolvedValue({ ok: true, datasets: [makeDatasetSummary()] });
    vi.mocked(api.generateSyntheticDataset)
      .mockRejectedValueOnce(new Error("Dataset already exists: synthetic-enterprise@1.0.0."))
      .mockResolvedValueOnce(syntheticResult({ dataset: "synthetic-enterprise@1.0.0", version: "1.0.0", replaced: true }));
    renderDatasets();
    const user = userEvent.setup();
    await screen.findByText("Synthetic Enterprise Retrieval Suite");
    await user.clear(screen.getByLabelText("Dataset version"));
    await user.type(screen.getByLabelText("Dataset version"), "1.0.0");
    const generate = screen.getByRole("button", { name: "Generate synthetic dataset" });
    await user.click(generate);
    expect(await screen.findByText("Synthetic dataset generation failed")).toBeInTheDocument();
    expect(screen.getByText(/Dataset already exists/)).toBeInTheDocument();
    const replace = screen.getByLabelText(/Replace existing version/);
    expect(replace).not.toBeChecked();
    await user.click(replace);
    expect(replace).toBeChecked();
    expect(screen.queryByText("Synthetic dataset generation failed")).not.toBeInTheDocument();
    await user.click(generate);
    await waitFor(() =>
      expect(api.generateSyntheticDataset).toHaveBeenLastCalledWith(
        { seed: 20260717, dataset_id: "synthetic-enterprise", version: "1.0.0", replace: true },
      ),
    );
    expect(await screen.findByText("Synthetic dataset generated")).toBeInTheDocument();
    expect(screen.getByText(/explicitly replaced/)).toBeInTheDocument();
  });
});


function datasetDetailForTest(): DatasetDetail {
  const summary = makeDatasetSummary();
  return {
    ok: true,
    manifest: summary.manifest,
    stats: summary.stats,
    validation: { valid: true, issue_counts: {}, issues: [] },
    queries: [],
    documents: [],
    judgments: [],
  };
}

describe("DatasetDetailPage canonical JSON download", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("downloads the displayed version, uses a safe filename and reports export failures", async () => {
    const detail = datasetDetailForTest();
    vi.mocked(api.dataset).mockResolvedValue(detail);
    const createObjectURL = vi.fn((_blob: Blob) => "blob:dataset-export");
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { value: createObjectURL, configurable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: revokeObjectURL, configurable: true });
    let downloadedFilename = "";
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      downloadedFilename = this.download;
    });
    vi.mocked(api.datasetExportText)
      .mockResolvedValueOnce('{"schema_version":"1.0","documents":[]}\n')
      .mockRejectedValueOnce(new Error("dataset export offline"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    const download = await screen.findByRole("button", { name: "Download dataset JSON" });
    await user.click(download);
    await waitFor(() =>
      expect(api.datasetExportText).toHaveBeenCalledWith("synthetic-enterprise", "1.0.0"),
    );
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    expect(createObjectURL.mock.calls[0][0]).toBeInstanceOf(Blob);
    expect(downloadedFilename).toBe("synthetic-enterprise-1.0.0.dataset.json");
    expect(clickSpy).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByRole("button", { name: "Download dataset JSON" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Download dataset JSON" }));
    expect(await screen.findByText("Dataset download failed")).toBeInTheDocument();
    expect(screen.getByText("dataset export offline")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Download dataset JSON" })).toBeEnabled());
    clickSpy.mockRestore();
  });
});


function datasetImportResult(overrides: Partial<DatasetImportResult> = {}): DatasetImportResult {
  return {
    ok: true,
    dataset: "imported-ui-test@2.0.0",
    dataset_id: "imported-ui-test",
    version: "2.0.0",
    name: "Imported UI Dataset",
    synthetic: true,
    documents: 52,
    queries: 27,
    judgments: 99,
    content_sha256: "b".repeat(64),
    replaced: false,
    ...overrides,
  };
}

describe("DatasetsPage canonical JSON import", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("rejects invalid JSON locally then imports a canonical bundle and refreshes the inventory", async () => {
    let imported = false;
    vi.mocked(api.datasets).mockImplementation(async () => ({
      ok: true,
      datasets: imported
        ? [makeDatasetSummary({ id: "imported-ui-test", version: "2.0.0", name: "Imported UI Dataset" })]
        : [],
    }));
    vi.mocked(api.importDataset).mockImplementation(async () => {
      imported = true;
      return datasetImportResult();
    });
    renderDatasets();
    const user = userEvent.setup();
    await screen.findByText("No datasets in this workspace");
    const fileInput = screen.getByLabelText("Dataset JSON file");
    await user.upload(fileInput, new File(["{not valid"], "broken.json", { type: "application/json" }));
    expect(await screen.findByText(/requires valid JSON/)).toBeInTheDocument();
    expect(api.importDataset).not.toHaveBeenCalled();
    const source = {
      manifest: { id: "imported-ui-test", version: "2.0.0" },
      documents: [],
      queries: [],
      judgments: [],
    };
    await user.upload(fileInput, new File([JSON.stringify(source)], "dataset.json", { type: "application/json" }));
    await waitFor(() => expect(api.importDataset).toHaveBeenCalledWith(source));
    expect(await screen.findByText("Dataset imported")).toBeInTheDocument();
    expect(screen.getByText(/52 documents, 27 queries, 99 judgments/)).toBeInTheDocument();
    expect(screen.getByText(/Synthetic provenance is preserved/)).toBeInTheDocument();
    expect(await screen.findByText("Imported UI Dataset")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open imported dataset" })).toBeInTheDocument();
  });

  it("blocks files over 2 MB locally and displays API validation failures", async () => {
    vi.mocked(api.datasets).mockResolvedValue({ ok: true, datasets: [makeDatasetSummary()] });
    vi.mocked(api.importDataset).mockRejectedValueOnce(new Error("Invalid dataset bundle at manifest: Field required"));
    renderDatasets();
    const user = userEvent.setup();
    await screen.findByText("Synthetic Enterprise Retrieval Suite");
    const fileInput = screen.getByLabelText("Dataset JSON file");
    await user.upload(fileInput, new File([new Uint8Array(2_000_001)], "huge.json", { type: "application/json" }));
    expect(await screen.findByText(/larger than the 2 MB local API body limit/)).toBeInTheDocument();
    expect(api.importDataset).not.toHaveBeenCalled();
    const source = { manifest: {}, documents: [], queries: [], judgments: [] };
    await user.upload(fileInput, new File([JSON.stringify(source)], "invalid-bundle.json", { type: "application/json" }));
    expect(await screen.findByText("Dataset import failed")).toBeInTheDocument();
    expect(screen.getByText(/Invalid dataset bundle at manifest/)).toBeInTheDocument();
    expect(screen.queryByText(/larger than the 2 MB/)).not.toBeInTheDocument();
  });
});


function relevanceQuery(id: string, text: string, category: string): QueryRecord {
  return {
    id,
    text,
    language: "en",
    category,
    difficulty: "easy",
    expected_answer: null,
    supporting_evidence: [],
    filters: {},
    access_context: null,
    metadata: {},
  };
}

describe("DatasetDetailPage relevance coverage filters", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("filters ground-truth rows by all judged document ids and isolates queries lacking a positive judgment", async () => {
    const detail = datasetDetailForTest();
    detail.queries = [
      relevanceQuery("q1", "Alpha policy", "policy"),
      relevanceQuery("q2", "Beta travel", "travel"),
      relevanceQuery("q3", "Gamma security", "security"),
    ];
    detail.judgments = [
      { query_id: "q1", document_id: "document-1", grade: 2, rationale: null },
      { query_id: "q1", document_id: "document-2", grade: 0, rationale: null },
      { query_id: "q2", document_id: "document-3", grade: 0, rationale: null },
      { query_id: "q3", document_id: "document-4", grade: 1, rationale: null },
    ];
    vi.mocked(api.dataset).mockResolvedValue(detail);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    await user.click(await screen.findByRole("tab", { name: "Relevance coverage" }));
    expect(await screen.findByText("Showing 3 of 3 queries")).toBeInTheDocument();
    expect(screen.getByText("Alpha policy")).toBeInTheDocument();

    const search = screen.getByRole("textbox", { name: "Search relevance coverage" });
    await user.type(search, "document-2");
    expect(await screen.findByText("Showing 1 of 3 queries")).toBeInTheDocument();
    expect(screen.getByText("Alpha policy")).toBeInTheDocument();
    expect(screen.getByText("document-2 · g0 · non-relevant")).toBeInTheDocument();
    expect(screen.queryByText("Beta travel")).not.toBeInTheDocument();

    await user.clear(search);
    await user.click(screen.getByRole("checkbox", { name: "Missing positive judgment only" }));
    expect(await screen.findByText("Showing 1 of 3 queries")).toBeInTheDocument();
    expect(screen.getByText("Beta travel")).toBeInTheDocument();
    expect(screen.queryByText("Alpha policy")).not.toBeInTheDocument();

    await user.type(search, "no-such-query-or-document");
    expect(await screen.findByText("No query matches these relevance filters")).toBeInTheDocument();
    expect(screen.getByText("Showing 0 of 3 queries")).toBeInTheDocument();

    await user.clear(search);
    await user.click(screen.getByRole("checkbox", { name: "Missing positive judgment only" }));
    expect(await screen.findByText("Showing 3 of 3 queries")).toBeInTheDocument();
    await user.type(search, "q3");
    expect(await screen.findByText("Showing 1 of 3 queries")).toBeInTheDocument();
    expect(screen.getByText("Gamma security")).toBeInTheDocument();
    await user.clear(search);
    await user.type(search, "security");
    expect(screen.getByText("Showing 1 of 3 queries")).toBeInTheDocument();
    // Search + missing-positive are a conjunction: the one security match has a positive judgment.
    await user.click(screen.getByRole("checkbox", { name: "Missing positive judgment only" }));
    expect(await screen.findByText("Showing 0 of 3 queries")).toBeInTheDocument();
    expect(screen.getByText("No query matches these relevance filters")).toBeInTheDocument();
  });
});

describe("DatasetDetailPage zero-judgment relevance coverage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows a zero-judgment query and includes it in missing-positive filtering", async () => {
    const detail = datasetDetailForTest();
    detail.queries = [relevanceQuery("q-empty", "No judgments yet", "policy")];
    detail.judgments = [];
    vi.mocked(api.dataset).mockResolvedValue(detail);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    await user.click(await screen.findByRole("tab", { name: "Relevance coverage" }));
    expect(await screen.findByText("Showing 1 of 1 queries")).toBeInTheDocument();
    expect(screen.getByText("No judgments recorded")).toBeInTheDocument();
    expect(screen.getByText("0 · warning")).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "Missing positive judgment only" }));
    expect(screen.getByText("Showing 1 of 1 queries")).toBeInTheDocument();
  });
});



describe("Datasets retained data", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("keeps the loaded dataset inventory and warns when a background refresh fails", async () => {
    vi.mocked(api.datasets)
      .mockResolvedValueOnce({ ok: true, datasets: [makeDatasetSummary()] })
      .mockRejectedValueOnce(new Error("datasets refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/datasets"]}>
          <DatasetsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Dataset inventory" })).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["datasets"] });
    });
    await waitFor(() => expect(api.datasets).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Datasets refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Dataset inventory" })).toBeInTheDocument();
  });

  it("keeps the loaded dataset detail and warns when its background refresh fails", async () => {
    const detail = datasetDetailForTest();
    vi.mocked(api.dataset)
      .mockResolvedValueOnce(detail)
      .mockRejectedValueOnce(new Error("dataset detail refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("button", { name: "Download dataset JSON" })).toBeInTheDocument();
    expect(screen.getByText(/datasheet not supplied/)).toBeInTheDocument();
    await waitFor(() => expect(api.dataset).toHaveBeenCalledTimes(1));
    await act(async () => {
      await queryClient.invalidateQueries({
        queryKey: ["dataset", "synthetic-enterprise", "1.0.0"],
      });
    });
    await waitFor(() => expect(api.dataset).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Dataset snapshot refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download dataset JSON" })).toBeInTheDocument();
  });
});


describe("DatasetDetailPage archived revision history", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows archived revision manifests from the read-only history endpoint", async () => {
    const detail = datasetDetailForTest();
    const archivedSha = "a".repeat(64);
    vi.mocked(api.dataset).mockResolvedValue(detail);
    vi.mocked(api.datasetHistory).mockResolvedValue({
      ok: true,
      dataset_id: "synthetic-enterprise",
      version: "1.0.0",
      current_sha256: detail.manifest.content_sha256,
      revisions: [
        {
          ...detail.manifest,
          content_sha256: archivedSha,
          created_at: "2026-01-01T09:00:00Z",
        },
      ],
    });
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Archived revision history (1)")).toBeInTheDocument();
    expect(screen.getByText(archivedSha)).toBeInTheDocument();
    expect(api.datasetHistory).toHaveBeenCalledWith("synthetic-enterprise", "1.0.0", expect.anything());
    expect(screen.getByText(detail.manifest.content_sha256 ?? "missing current")).toBeInTheDocument();

    vi.mocked(api.datasetRevisionExportText).mockResolvedValue('{"archived":true}\n');
    const createObjectURL = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:archived-export");
    const revokeObjectURL = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
    let downloadedFilename = "";
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      downloadedFilename = this.download;
    });
    await userEvent.setup().click(screen.getByRole("button", { name: "Download archived JSON" }));
    await waitFor(() =>
      expect(api.datasetRevisionExportText).toHaveBeenCalledWith("synthetic-enterprise", "1.0.0", archivedSha),
    );
    expect(downloadedFilename).toBe("synthetic-enterprise-1.0.0-aaaaaaaaaaaa.dataset.json");
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    clickSpy.mockRestore();
    createObjectURL.mockRestore();
    revokeObjectURL.mockRestore();
  });
});


describe("DatasetDetailPage datasheet status", () => {
  it("labels a present structured datasheet", async () => {
    const detail = datasetDetailForTest();
    detail.stats.datasheet_present = true;
    vi.mocked(api.dataset).mockResolvedValue(detail);
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/datasheet present/)).toBeInTheDocument();
  });
});


describe("DatasetDetailPage incremental corpus rendering", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders at most 100 documents, loads more on request, and resets the window when search changes", async () => {
    const detail = datasetDetailForTest();
    detail.documents = Array.from({ length: 250 }, (_, index) => ({
      id: `doc-${String(index + 1).padStart(3, "0")}`,
      title: `Document ${index + 1}`,
      text: `Synthetic document body ${index + 1}`,
      language: "en",
      uri: null,
      metadata: {},
      identifiers: {},
      allowed_principals: null,
    }));
    vi.mocked(api.dataset).mockResolvedValue(detail);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/datasets/synthetic-enterprise?version=1.0.0"]}>
          <Routes>
            <Route path="/datasets/:datasetId" element={<DatasetDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    expect(await screen.findByText("Showing 100 of 250 matching documents")).toBeInTheDocument();
    expect(screen.getByText("Document 1")).toBeInTheDocument();
    expect(screen.queryByText("Document 150")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Show 100 more documents" }));
    expect(screen.getByText("Showing 200 of 250 matching documents")).toBeInTheDocument();
    expect(screen.getByText("Document 150")).toBeInTheDocument();
    expect(screen.queryByText("Document 251")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Show 100 more documents" }));
    expect(screen.getByText("Showing 250 of 250 matching documents")).toBeInTheDocument();
    expect(screen.getByText("Document 250")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show 100 more documents" })).not.toBeInTheDocument();
    const search = screen.getByRole("textbox", { name: "Search corpus documents" });
    await user.type(search, "doc-24");
    expect(await screen.findByText("Showing 10 of 10 matching documents")).toBeInTheDocument();
    await user.clear(search);
    expect(await screen.findByText("Showing 100 of 250 matching documents")).toBeInTheDocument();
  });
});
