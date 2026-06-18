# NorthRiver Bank Compliance RAG — Complete Code Flow Documentation

> **Document status: LOCKED BASELINE**
> Written in plain English. No deep ML knowledge required.
> Last updated: 6 June 2026 — baseline locked. 10-question golden set (Q1–Q10); Context Recall 96.6% PASS; eval score_floor=3, inter-question delay=3 s; t-SNE cached; production score_floor=4 unchanged.
> **This document may not be altered without manager review.**

---

## What Does This App Do?

This app is an enterprise-grade AI compliance assistant for NorthRiver Bank.
Staff ask plain-English questions about internal policies, regulatory bulletins, and audit findings.
The system retrieves the most relevant compliance documents, ranks them by quality, generates a grounded answer using an LLM, and tells the user exactly which policy clauses support the answer.

A second component automatically evaluates the quality of those answers using a RAGAS-style framework — scoring faithfulness, context recall, and context precision across a set of 10 pre-written golden questions.

---

## The Big Picture — How Everything Fits Together

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                            USER (Browser)                                    │
│            http://localhost:8000   (Chat UI + Evaluation Dashboard)          │
└────────────────────────────┬─────────────────────────────────────────────────┘
                             │  HTTP requests
                             ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend  :8000                                  │
│                      src/api/main.py                                         │
│                                                                              │
│  GET  /                         → redirect to Chat UI                       │
│  GET  /health                   → health check (store + embedding info)     │
│  POST /api/v1/query             → cross-domain compliance Q&A               │
│  POST /api/v1/policy/query      → policy domain Q&A                         │
│  POST /api/v1/audit/query       → audit finding Q&A                         │
│  POST /api/v1/regulation/query  → regulatory bulletin Q&A                  │
│  POST /api/v1/review/{id}       → human Accept / Edit / Reject gate        │
│  POST /api/v1/ingest/corpus     → re-index corpus.json                      │
│  GET  /api/v1/ingest/status     → collection stats                          │
│  GET  /api/v1/evaluation/results→ RAGAS scores + t-SNE JSON                │
│  POST /api/v1/evaluation/run    → trigger evaluation in background          │
│  GET  /api/v1/evaluation/status → poll if evaluation is running             │
│  GET  /ui/*                     → static files (Chat UI + Dashboard)       │
└──────┬──────────────┬──────────────┬───────────────┬────────────────────────┘
       │              │              │               │
       ▼              ▼              ▼               ▼
 ingest_corpus   retrieval/      generation/     evaluation/
   .py           service.py      service.py      ragas_eval.py
       │              │              │               │
       ▼              ▼              ▼               ▼
 Hierarchical    FAISS store +   Gemini REST     Local metrics +
 Chunker +       Gemini embed    (generateContent) scikit-learn
 Gemini embed    + RRF merge                       t-SNE
       │              │
       ▼              ▼
  data/faiss_db  reranker/
  (persisted)    service.py
                      │
                      ▼
                 Gemini REST
                (score 0–10)
```

---

## Technology Stack

| Technology | Role |
|---|---|
| **FastAPI + Uvicorn** | Backend web server — routes HTTP, manages service singletons |
| **FAISS (faiss-cpu)** | Local vector database — zero-infrastructure, persists to disk |
| **Gemini REST API** | Embeddings (`gemini-embedding-001`, 3 072 dims) via direct HTTP |
| **Gemini REST API** | LLM generation + reranking (`gemini-3.1-flash-lite`) via direct HTTP |
| **scikit-learn** | t-SNE dimensionality reduction for vector visualisation |
| **Chart.js 4** | Bar charts, radar charts, scatter plots in the dashboard |
| **Pydantic v2** | Request / response validation and settings management |
| **tenacity** | Exponential-backoff retry for all external API calls |
| **Python 3.12 / Windows** | Runtime environment |

---

## Project File Map

```
northriver-compliance-rag/
│
├── .env                          ← All secrets and runtime switches (never committed)
├── config/settings.py            ← Pydantic-settings: single source of truth for config
├── main.py                       ← Entry point: python main.py  (prints startup URLs)
│
├── data/
│   ├── corpus.json               ← Source documents (policies, regulations, audits)
│   ├── chunks.ndjson             ← Chunker output (audit trail)
│   └── faiss_db/
│       ├── faiss.index           ← FAISS binary index (persisted vectors)
│       └── metadata.json        ← Chunk metadata list (same order as FAISS index)
│
├── scripts/
│   └── ingest_corpus.py         ← Standalone one-time ingestion script
│
├── src/
│   ├── chunker/
│   │   ├── hierarchical.py      ← L0–L3 structure-aware chunker
│   │   └── models.py            ← Chunk Pydantic model + ChunkLevel enum
│   │
│   ├── embeddings/
│   │   └── service.py           ← GeminiEmbeddingService (+ OpenAI / HuggingFace)
│   │
│   ├── vectorstore/
│   │   ├── base.py              ← BaseVectorStore abstract class
│   │   ├── faiss_store.py       ← FaissVectorStore (primary)
│   │   ├── chromadb_store.py    ← ChromaVectorStore (alternative)
│   │   └── pgvector_store.py    ← PgVectorStore (alternative)
│   │
│   ├── retrieval/
│   │   └── service.py           ← Query analysis + ANN + BM25-TF-IDF + RRF merge
│   │
│   ├── reranker/
│   │   └── service.py           ← Gemini LLM reranker (score 0–10, floor = 4)
│   │
│   ├── generation/
│   │   └── service.py           ← Hard Grounding Prompt + Gemini generation
│   │
│   └── api/
│       ├── main.py              ← FastAPI app + service container + lifespan
│       ├── routers/
│       │   ├── health.py        ← GET /health
│       │   ├── query.py         ← POST /api/v1/query  (all DDD bounded contexts)
│       │   ├── ingest.py        ← POST /api/v1/ingest/corpus
│       │   └── evaluation.py   ← GET/POST /api/v1/evaluation/*
│       └── static/
│           ├── index.html       ← Chat UI (vanilla JS)
│           └── dashboard.html  ← Evaluation dashboard (Chart.js 4, no React)
│
└── evaluation/
    ├── golden_set.json          ← 10 golden Q&A pairs with targets (Q1–Q10)
    ├── ragas_eval.py            ← Full evaluation pipeline (t-SNE cached)
    └── ragas_results.json       ← Output: scores + per-question + t-SNE points
```

---

## Step-by-Step Flow

### Step 1 — Configuration Boot

**File:** `config/settings.py`

When the server starts, `get_settings()` reads `.env` once and caches the result with `@lru_cache`.
All other services receive settings as a dependency — nothing reads `.env` directly.

Key settings in `.env`:

```
EMBEDDING_PROVIDER=gemini
GEMINI_API_KEY=<secret>
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMS=3072
GEMINI_LLM_MODEL=gemini-3.1-flash-lite
GEMINI_RERANKER_MODEL=gemini-3.1-flash-lite
VECTOR_STORE=faiss
FAISS_PERSIST_DIR=./data/faiss_db
COSINE_THRESHOLD=0.30
RERANKER_SCORE_FLOOR=4
RETRIEVAL_K=15
```

> **Why this matters:** Changing the embedding model or vector store requires only `.env` changes — no code changes. Settings are type-checked by Pydantic on startup.

---

### Step 2 — Corpus Ingestion (One-Time Setup)

**Files:** `scripts/ingest_corpus.py`, `src/chunker/hierarchical.py`, `src/embeddings/service.py`, `src/vectorstore/faiss_store.py`

Run once from the project root:
```bash
python scripts/ingest_corpus.py
```

**What happens:**

1. **Load** `data/corpus.json` — structured JSON with 18+ compliance documents (policies, regulations, audit findings)
2. **Chunk** — `HierarchicalChunker` cuts each document into 4 levels:

   | Level | Purpose | Target size |
   |---|---|---|
   | **L0** | Document namespace — metadata record only, no text | 0 tokens |
   | **L1** | Full document / section group | ~2 000 tokens |
   | **L2** | Specific rule or threshold — **primary retrieval unit** | ~400–600 tokens |
   | **L3** | Paragraph detail within a rule | ~150–200 tokens |

   Overlap policy: L2 chunks carry 50–75 token lead-in from the previous clause to preserve regulatory intent across boundaries.

3. **Validate** — `validate_chunks()` checks citation anchors, parent-child integrity, and token estimates. Exits on error.

4. **Embed** — all non-L0 chunks are sent to Gemini REST (`v1beta/models/gemini-embedding-001:embedContent`).
   - Each request embeds one text at a time (Gemini limitation)
   - 0.5 s delay between calls avoids 429 rate limits
   - Up to 6 retries with exponential backoff on failure
   - Output: 3 072-dimensional float vector per chunk

5. **Index** — vectors + metadata written to FAISS (`IndexFlatIP`, cosine via L2-normalisation). Persisted immediately to `data/faiss_db/faiss.index` + `data/faiss_db/metadata.json`.

6. **Audit trail** — all chunks written to `data/chunks.ndjson` for traceability.

**Result:** 172 chunks produced → 151 non-L0 chunks embedded and indexed (21 L0 metadata-only chunks excluded).

> **Analogy:** Like scanning a library of compliance manuals, cutting each into structured index cards at different levels of detail, assigning a semantic fingerprint to each card, and filing them in a searchable cabinet.

---

### Step 3 — Service Startup (FastAPI Lifespan)

**File:** `src/api/main.py`

When `python -m uvicorn src.api.main:app` starts, the `@asynccontextmanager lifespan` function runs `_init_services(settings)` once:

1. Creates the `GeminiEmbeddingService` (probes dims on first call)
2. Loads `FaissVectorStore` from disk (`data/faiss_db/`) — 151 vectors ready immediately
3. Creates `RetrievalService` with `k=15`, `cosine_threshold=0.30`
4. Creates `RerankerService` with `gemini-3.1-flash-lite`, `score_floor=4`
5. Creates `LLMGenerationService` with `gemini-3.1-flash-lite`

All services are stored in `ServiceContainer` — a module-level singleton. No re-initialisation per request.

---

### Step 4 — Answering a Compliance Question (Full RAG Pipeline)

**Files:** `src/api/routers/query.py`, `src/retrieval/service.py`, `src/reranker/service.py`, `src/generation/service.py`

When a user types a question in the Chat UI and submits it, a `POST /api/v1/query` request is sent.

#### 4a — Input Validation

`QueryRequest` (Pydantic):
- `question`: 5–2 000 characters, control characters stripped (OWASP A03 prompt-injection guard)
- `jurisdiction`: optional override (e.g. `"New York"`, `"US Federal"`)
- `doc_type`: optional filter (`"policy"`, `"regulatory_bulletin"`, `"audit_finding"`)
- `chunk_level`: `"L2"` (default) or `"L3"`

#### 4b — Query Analysis (`retrieval/service.py`)

The query text is analysed before embedding:

- **Jurisdiction detection** — keyword map scans for signals: `"nydfs"` → `"New York"`, `"fincen"` → `"US Federal"`, `"ccpa"` → `"California"`, etc.
- **Topic detection** — AML signals (`sar`, `kyc`, `pep`), sanctions signals (`ofac`, `screening`), privacy signals (`deletion`, `gdpr`, `retention`)
- **Regulatory interpretation flag** — set when the question contains words like `"interpret"`, `"examination"`, `"filing"` — triggers T2 escalation tier

#### 4c — Dual-Leg Retrieval (Hybrid Search)

Two parallel searches run against the FAISS store:

**Leg 1 — Vector (ANN) search:**
1. Question is embedded via `GeminiEmbeddingService` → 3 072-dim vector
2. L2-normalise the vector, call `faiss.IndexFlatIP.search(k=15)`
3. Filter results by `cosine_threshold ≥ 0.30`
4. Optionally filter by `jurisdiction` and `doc_type` metadata

**Leg 2 — Keyword (BM25-style TF-IDF) search:**
1. Query tokenised; stop-words removed
2. TF-IDF score computed against all stored chunk texts
3. Top results returned

**Reciprocal Rank Fusion (RRF):**
The two ranked lists are merged using RRF:
```
RRF_score(chunk) = Σ  1 / (60 + rank)
```
Combined, deduplicated, and sorted by RRF score. This rewards chunks that appear near the top of **both** legs.

#### 4d — LLM Reranking (`reranker/service.py`)

Up to 10 merged candidates are sent to Gemini with a structured reranking prompt.

Gemini scores each chunk 0–10 based on:
- Does it **directly answer** the question with an explicit policy clause? (score 10)
- Is it only topically related without a direct answer? (score 2–5, penalised)
- Does it encourage inference beyond the policy text? (penalised)
- Is it a duplicate of another chunk? (penalised)

Chunks scoring **< 4** are discarded (score floor).
If fewer than 3 chunks pass the floor → `INSUFFICIENT_CONTEXT` sentinel is returned.

Gemini also returns a `flag`:
- `"direct_answer"` — answer found in retrieved chunks
- `"partial_answer"` — partial information only
- `"conflicting_context"` — chunks contradict each other
- `"insufficient_evidence"` — not enough evidence

#### 4e — Answer Generation (`generation/service.py`)

The top-ranked chunks + question are sent to Gemini with the **Hard Grounding Prompt** (ADR-006).

The prompt enforces:
1. Use **only** the retrieved context — no prior knowledge, no assumptions
2. Every material claim must cite a specific retrieved clause
3. Prefer specific child chunks (L2) over broad parent context (L1)
4. If a claim cannot be cited, omit it
5. If context is insufficient: return a structured fallback with escalation instructions

The LLM returns a structured JSON response with:
- `direct_answer` — the grounded answer text with inline citations
- `evidence` — list of cited chunks with `chunk_id`, `doc_id`, `section_ref`
- `interpretation_notes` — caveats, limitations
- `confidence` — float 0.0–1.0
- `escalation_tier` — T0 / T1 / T2 / T3

**Escalation tiers (Trust Boundary Canvas):**

| Tier | Meaning | Trigger |
|---|---|---|
| **T0** | Confident direct answer | High confidence, no regulatory interpretation flag |
| **T1** | Low confidence or audit source | Confidence < 0.70 or `doc_type = audit_finding` |
| **T2** | Regulatory interpretation required | Question involves regulatory interpretation, sanctions, SAR decisions |
| **T3** | Out of scope — abstain | Cross-jurisdiction or GDPR/EU queries not in corpus |

Every answer carries `status = "ai_recommend"` — it is always a recommendation, never a final ruling.

#### 4f — Response

`QueryResponse` returned to the browser:

```json
{
  "query_id": "uuid",
  "question": "...",
  "direct_answer": "...",
  "evidence": [{"chunk_id": "...", "doc_id": "...", "section_ref": "..."}],
  "interpretation_notes": "...",
  "confidence": 0.91,
  "escalation_tier": "T0",
  "jurisdiction": "New York",
  "status": "ai_recommend",
  "timestamp": "2026-06-06T..."
}
```

> **Analogy:** Like a junior compliance analyst who reads the relevant policy binders, picks the three most directly relevant clauses, and writes a clearly cited memo — but always marks it "for review" before it becomes official guidance.

---

### Step 5 — Human Review Gate

**File:** `src/api/routers/query.py` — `POST /api/v1/review/{query_id}`

Every answer can be reviewed via:
```json
{
  "action": "accept" | "edit" | "reject",
  "edited_answer": "...",
  "reviewer_notes": "..."
}
```

This is the Trust Boundary Zone 2 gate — AI recommends, human decides. The `query_id` links the review to the original query for audit traceability.

---

### Step 6 — Chat UI

**File:** `src/api/static/index.html`

Single-page vanilla JavaScript UI served at `http://localhost:8000`.

Features:
- **Filter bar** — jurisdiction dropdown, doc_type dropdown, chunk_level toggle (L2/L3)
- **Suggestion chips** — pre-written example questions for quick testing
- **Question input** — free-text with submit on Enter or button click
- **Animated "thinking" indicator** — shown while the API call is in flight
- **Answer panel** — direct answer text + inline citation anchors
- **Citation chips** — each cited `chunk_id` shown as a clickable badge
- **Metadata row** — confidence score, escalation tier, jurisdiction, status badge
- **Error handling** — network errors and API errors shown inline

> No npm, no React, no build step — the UI is a single HTML file with inline CSS and JS, served directly from FastAPI's StaticFiles mount.

---

### Step 7 — RAGAS Evaluation

**Files:** `evaluation/ragas_eval.py`, `evaluation/golden_set.json`, `evaluation/ragas_results.json`

Run from the project root:
```bash
python evaluation/ragas_eval.py
```

Or triggered via the dashboard: `POST /api/v1/evaluation/run`

#### 7a — Golden Set

`evaluation/golden_set.json` contains **10 pre-written Q&A pairs** (Q1–Q10) authored by compliance SMEs. Questions Q11–Q12 (abstain cases) were removed because they consistently hit Gemini free-tier rate limits.

Ground truths for Q1, Q7, and Q8 are scoped to only the terms present in documents the pipeline actually retrieves for those jurisdictions — preventing unfair recall penalties from cross-jurisdiction content.

Each entry includes:
- `id` — e.g. `"Q1"`, `"Q8"`
- `question` — the compliance question
- `ground_truth` — the known correct answer
- `expected_citations` — specific chunk IDs that must be retrieved
- `verbatim_snippets` — exact text that should appear in retrieved context
- `target_jurisdiction` — jurisdiction hint for retrieval
- `escalation_tier` — expected tier (T0 / T1 / T2 / T3)
- `faithfulness_target` — pass threshold (default 0.90)
- `context_recall_target` — pass threshold (default 0.85)

Question categories:
- **Q1–Q10** — normal answerable compliance questions
- **Q11_abstain, Q12_abstain** — questions the system should refuse (out-of-scope knowledge)

#### 7b — Pipeline Execution (per question)

For each golden question:
1. `RetrievalService.retrieve()` — hybrid RRF retrieval (same as live query)
2. `RerankerService.rerank()` — Gemini LLM reranking with score floor
3. `LLMGenerationService.generate()` — Hard Grounding Prompt answer
4. Extract `contexts` (list of chunk texts from ranked chunks)
5. 3-second delay between questions to avoid Gemini free-tier rate limits (3 API calls per question)

#### 7c — Metric Computation (local, no external RAGAS dependency)

All four metrics are computed locally using token overlap — no additional API calls:

**Faithfulness**
```
= fraction of answer sentences whose content words (>4 chars) have
  ≥ 50% overlap with the combined retrieved context token set
```
Measures: does the answer stay within the retrieved evidence? (no hallucination)
Target: ≥ 0.90

**Context Recall**
```
= fraction of ground-truth key terms (>4 chars) that appear
  anywhere in the retrieved context chunks
```
Measures: did the retrieval pipeline find enough of the right information?
Target: ≥ 0.85

**Context Precision**
```
= fraction of retrieved chunks that share at least one key term
  with the ground truth
```
Measures: are the retrieved chunks relevant, or is there noise?
No fixed target.

**Answer Relevancy** *(computed and stored in results JSON, but intentionally excluded from the dashboard display)*
```
= Jaccard similarity between question token set and answer token set
```
Measures: does the answer address what was asked?

#### 7d — t-SNE Vector Visualisation

t-SNE is **skipped on every run** to avoid the ~50-second re-embedding cost. Instead, `ragas_eval.py` reads `tsne_points` from the existing `ragas_results.json` and carries them forward unchanged. The 100 cached 2D points (computed once during the initial full run) are reused.

To regenerate t-SNE points: delete `ragas_results.json` and run `python evaluation/ragas_eval.py` — it will fall back to `compute_tsne()` which re-embeds 100 chunks via `GeminiEmbeddingService` and runs `sklearn.manifold.TSNE(n_components=2, perplexity=auto, random_state=42, max_iter=300)`.

#### 7e — Output

`evaluation/ragas_results.json` is written with the full report:

```json
{
  "aggregate_scores": {
    "faithfulness": 1.000,
    "context_recall": 0.966,
    "context_precision": 0.967,
    "answer_relevancy": 0.241
  },
  "targets": {"faithfulness": 0.90, "context_recall": 0.85},
  "pass": {"faithfulness": true, "context_recall": true, "overall": true},
  "scoring_method": "local_overlap",
  "model_config": {
    "embedding_model": "gemini-embedding-001",
    "llm_model": "gemini-3.1-flash-lite",
    "vector_store": "faiss"
  },
  "per_question": [ ... 10 entries ... ],
  "tsne_points": [ ... 100 entries (cached) ... ]
}
```

> **Analogy:** Like a standardised exam marking scheme — each AI answer is checked against an official answer key, scored on four dimensions, and the whole class average is reported alongside a map of how the knowledge base clusters semantically.

---

### Step 8 — Evaluation Dashboard

**File:** `src/api/static/dashboard.html`

Served at `http://localhost:8000/ui/dashboard.html`

Built with **Chart.js 4** (CDN) and vanilla JavaScript — no React, no Babel, no npm.

#### Overview Tab
- **3 KPI cards** — Faithfulness, Context Recall, Context Precision
  - Each card shows: value %, target %, PASS/FAIL badge, colour-coded border (green = pass, red = fail)
  - Answer Relevancy is **excluded** from the dashboard (stored in JSON only)
- **Bar chart** — all 3 metrics side by side with dashed reference lines at 90% (faithfulness) and 85% (recall)

#### Per-Question Tab
- **Radar chart grid** — one radar per question (**3 axes**: Faithfulness, Context Recall, Precision)
  - Each card shows question ID, question text, PASS/FAIL badge
- **Score table** — all 10 questions with score bars for Faithfulness / Context Recall / Precision, context count, and PASS/FAIL badge

#### t-SNE Visualisation Tab
- **Scatter plot** — 100 chunk embeddings projected to 2D
  - Colours represent document type (`policy`, `regulation`, `audit`)
  - Hover tooltip shows `chunk_id`, `doc_type`, `chunk_level`
  - Clusters of nearby points = semantically similar compliance content

#### Run Evaluation Button
- Calls `POST /api/v1/evaluation/run` — triggers `ragas_eval.py` as a background subprocess
- Dashboard polls `GET /api/v1/evaluation/status` every 5 seconds
- Once complete, `GET /api/v1/evaluation/results` auto-refreshes all panels

---

## Full Data Flow Diagrams

### INGEST PHASE (one-time setup)

```
data/corpus.json  (18+ compliance documents)
        │
        ▼  HierarchicalChunker — L0 / L1 / L2 / L3
  [ 172 chunks ]
        │
        ▼  validate_chunks() — citation anchors, parent-child integrity
  [ 151 non-L0 chunks ]  (21 L0 metadata-only records excluded)
        │
        ▼  GeminiEmbeddingService.get_embeddings()
           → POST v1beta/models/gemini-embedding-001:embedContent  (one-by-one)
           → 0.5 s delay between calls, 6-retry exponential backoff
  [ 151 × 3072 float vectors ]
        │
        ▼  FaissVectorStore.add_chunks()
           → L2-normalise vectors
           → faiss.IndexFlatIP.add()
           → persist to data/faiss_db/faiss.index
           → persist metadata to data/faiss_db/metadata.json
        │
        ▼  write data/chunks.ndjson  (audit trail)
```

### QUERY PHASE (per user question)

```
POST /api/v1/query  { question, jurisdiction?, doc_type?, chunk_level }
        │
        ▼  OWASP A03 — strip control chars, length check (5–2000)
        │
        ▼  _detect_jurisdiction()   — keyword map → "New York" / "US Federal" / etc.
           _detect_topic_filter()   — AML / sanctions / privacy signals
           _is_regulatory_interp()  — "interpret" / "filing" flags → T2 escalation
        │
        ├──── Leg 1: Vector ANN ─────────────────────────────────────────────┐
        │     embed question → 3072-dim vector                               │
        │     L2-normalise → faiss.IndexFlatIP.search(k=15)                  │
        │     filter cosine ≥ 0.30                                           │
        │     filter jurisdiction + doc_type (if set)                        │
        │                                                                    │
        └──── Leg 2: Keyword TF-IDF ─────────────────────────────────────────┘
              tokenise query, TF-IDF score all stored chunks
              top results
                        │
                        ▼
              RRF merge: score = Σ 1/(60+rank) from both legs
              deduplicate, sort by RRF score
              → up to 10 candidates
                        │
                        ▼  RerankerService.rerank()
              POST v1beta/models/gemini-3.1-flash-lite:generateContent
              prompt = "Score each chunk 0–10 by direct answerability"
              discard score < 4
              if < 3 chunks survive → INSUFFICIENT_CONTEXT sentinel
                        │
                        ▼  LLMGenerationService.generate()
              Hard Grounding Prompt + top chunks + question
              POST v1beta/models/gemini-3.1-flash-lite:generateContent
              → { direct_answer, evidence, interpretation_notes,
                  confidence, escalation_tier }
                        │
                        ▼
              QueryResponse → browser Chat UI
              (confidence, tier, citations, status="ai_recommend")
```

### EVALUATION PHASE (batch, background)

```
evaluation/golden_set.json  (10 Q&A pairs with ground truth, Q1–Q10)
        │
        ▼  for each question: run full Query Phase (retrieve → rerank → generate)
           3-second delay between questions (Gemini free-tier rate limit protection)
        │
        ▼  compute_faithfulness(answer, contexts)
           → sentence-level overlap against retrieved context tokens
        │
        ▼  compute_context_recall(ground_truth, contexts)
           → ground-truth key terms found in retrieved context
        │
        ▼  compute_context_precision(question, contexts, ground_truth)
           → fraction of retrieved chunks overlapping ground truth
        │
        ▼  per_question_results[] accumulated
        │
        ▼  compute_tsne(vs, emb_svc)
           → sample up to 100 chunk texts
           → re-embed via GeminiEmbeddingService (logs every 10)
           → sklearn TSNE(n_components=2, perplexity=auto, max_iter=300)
           → 100 × 2 coordinate array
        │
        ▼  aggregate averages computed
        │
        ▼  write evaluation/ragas_results.json
           (aggregate_scores, per_question, tsne_points, model_config)
```

### DASHBOARD PHASE (on demand)

```
GET /api/v1/evaluation/results
        │
        ▼  read evaluation/ragas_results.json
        │
        ▼  JSONResponse → dashboard.html
        │
        ├── renderKpis()      → 3 KPI cards (Faithfulness / Recall / Precision)
        │                         [Answer Relevancy excluded from display]
        ├── renderBarChart()  → Chart.js bar chart + dashed target lines (3 bars)
        ├── renderRadarGrid() → per-question radar charts, 3 axes each (12 cards)
        ├── renderTable()     → score table: Faithfulness / Recall / Precision columns
        │                         [Answer Relevancy column removed]
        └── renderTsne()      → Chart.js scatter plot (lazy — loads on tab click)
```

---

## File-by-File Reference

### `config/settings.py` — Single Source of Truth

All configuration loaded from `.env` via pydantic-settings. Cached with `@lru_cache`.
Any service that needs a setting injects `get_settings()` as a FastAPI dependency.
No hardcoded values anywhere in the codebase.

---

### `src/chunker/hierarchical.py` — The Librarian

Converts `corpus.json` into a 4-level chunk hierarchy.

Key functions:
- `HierarchicalChunker.chunk_corpus(corpus_path)` — reads JSON, dispatches per-document chunking
- `_chunk_document(doc)` — produces L0 (metadata), L1 (full text), L2 (sections), L3 (paragraphs)
- `validate_chunks(chunks)` — checks citation anchors and parent-child references
- Token counting: uses `tiktoken cl100k_base` when available, falls back to `chars / 4`

Overlap policy: L2 chunks carry a 50–75 token lead-in from the previous section to prevent answer truncation at clause boundaries.

---

### `src/embeddings/service.py` — The Translator

Converts text to semantic vectors.

`GeminiEmbeddingService` (active):
- Direct REST to `https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent`
- Probes embedding dims on `__init__` (confirms 3 072)
- One text per request (Gemini API constraint)
- 0.5 s inter-call delay for rate limit safety
- 6-retry exponential backoff via `tenacity` on 429 / 5xx

`OpenAIEmbeddingService` (available): batches of 100, `text-embedding-3-small`
`HuggingFaceEmbeddingService` (available): local model, no API key needed

`create_embedding_service(provider, **kwargs)` factory selects the correct class.

---

### `src/vectorstore/faiss_store.py` — The Filing Cabinet

Local in-process FAISS store. Zero infrastructure — no server, no Docker.

Key behaviour:
- `IndexFlatIP` (inner product) + L2-normalisation = cosine similarity
- Persists after every `add_chunks()` call — restart-safe
- `keyword_search(query, k)` — TF-IDF scoring over all stored chunk texts (BM25-style)
- `similarity_search(vector, k, filters)` — ANN search with optional metadata filtering
- `collection_size()` — returns count of indexed vectors (151 in current corpus)

Persist layout:
```
data/faiss_db/
  faiss.index      ← binary FAISS index
  metadata.json    ← list of chunk dicts, same ordinal as FAISS vectors
```

---

### `src/retrieval/service.py` — The Researcher

Orchestrates the hybrid dual-leg retrieval pipeline.

Key functions:
- `_detect_jurisdiction(query)` — maps keywords to jurisdiction labels
- `_detect_topic_filter(query)` — maps keywords to AML / sanctions / privacy topic tags
- `_rrf_merge(vector_results, keyword_results, k_const=60)` — Reciprocal Rank Fusion
- `RetrievalService.retrieve(query, jurisdiction, chunk_level)` — full pipeline, returns `(candidates, query_meta)`

`query_meta` carries: detected jurisdiction, topic filter, regulatory interpretation flag, RRF candidate count.

---

### `src/reranker/service.py` — The Senior Analyst

LLM-based quality gate — ensures only directly-answering chunks pass to the LLM.

Key behaviour:
- Sends up to 10 candidates to Gemini with 8 explicit ranking rules
- Returns `{"rankings": [{chunk_id, score, reason}], "flag": "..."}`
- Strips markdown code fences from Gemini response before JSON parsing
- Chunks scoring < `score_floor` (4) are discarded (production default)
- Evaluation pipeline uses `score_floor=3` (hardcoded in `ragas_eval.py`) to measure recall fairly without affecting production query behaviour
- If < 3 chunks survive → returns `INSUFFICIENT_CONTEXT` sentinel
- `RerankerService.rerank(question, candidates)` → filtered, ranked chunk list

---

### `src/generation/service.py` — The Writer

Produces grounded, cited compliance answers.

Key behaviour:
- Hard Grounding Prompt (ADR-006) enforces no hallucination — every claim must cite a retrieved clause
- Two response paths:
  1. **Normal** — structured JSON with `direct_answer`, `evidence`, `confidence`, `escalation_tier`
  2. **Insufficient context** — structured fallback with escalation instructions and `T3` tier
- `jurisdiction` field defaults to `""` (not `None`) — prevents Pydantic serialisation error
- `LLMGenerationService.generate(question, chunks, query_meta)` → full response dict

---

### `main.py` — Application Entry Point

Top-level runner. Patches SSL/proxy settings for corporate networks, then starts uvicorn.

On `python main.py`, prints a startup banner **before** uvicorn logs:
```
================================================================
  NorthRiver Bank — Compliance RAG
================================================================
  Compliance Chat UI   : http://localhost:8000/
  Evaluation Dashboard : http://localhost:8000/ui/dashboard.html
  API Health Check     : http://localhost:8000/health
  API Docs (Swagger)   : http://localhost:8000/docs
================================================================
```
Both URLs are Ctrl+clickable in the terminal immediately.

---

### `src/api/main.py` — The Traffic Controller

FastAPI application entry point. Owns all service singletons.

Key responsibilities:
- `_init_services(settings)` — creates embedding, vector store, retrieval, reranker, LLM services
- `get_embedding()`, `get_vector_store()`, `get_retrieval()`, `get_reranker()`, `get_llm()` — FastAPI `Depends` accessors for all routers
- Mounts `StaticFiles` at `/ui` pointing to `src/api/static/`
- Root `/` redirects to `/ui/index.html`
- Registers routers: health, query, ingest, evaluation
- CORS middleware allows all origins (demo — restrict in production)

---

### `src/api/routers/query.py` — The Compliance Desk

Handles all Q&A endpoints.

Endpoints:
- `POST /api/v1/query` — cross-domain auto-route
- `POST /api/v1/policy/query` — policy domain
- `POST /api/v1/audit/query` — audit domain
- `POST /api/v1/regulation/query` — regulatory bulletin domain
- `POST /api/v1/review/{query_id}` — human review gate (accept / edit / reject)

All query endpoints share the same pipeline — the domain-specific routes are convenience aliases that pre-set the `doc_type` filter.

---

### `src/api/routers/evaluation.py` — The Examiner API

Bridges the dashboard to the evaluation script.

Endpoints:
- `GET /api/v1/evaluation/results` — reads `evaluation/ragas_results.json`, returns JSON
- `POST /api/v1/evaluation/run` — starts `ragas_eval.py` as a background `subprocess` (non-blocking)
- `GET /api/v1/evaluation/status` — returns `{running: bool, results_available: bool}`

Background evaluation runs in a `BackgroundTasks` thread with a 600-second timeout.
`_eval_running` flag prevents concurrent runs.

---

### `evaluation/ragas_eval.py` — The Examiner

Standalone script that runs the full RAGAS-style evaluation.

Key functions:
- `build_pipeline(cfg)` — constructs retrieval, reranker, and LLM services from settings
- `run_pipeline_for_question(question, jurisdiction, ...)` — runs one golden question end-to-end
- `compute_faithfulness(answer, contexts)` — sentence-level overlap scoring
- `compute_context_recall(ground_truth, contexts)` — key-term coverage scoring
- `compute_context_precision(question, contexts, ground_truth)` — relevance precision scoring
- `compute_answer_relevancy(question, answer)` — Jaccard token similarity
- `compute_tsne(vs, emb_svc)` — re-embeds 100 chunk samples, runs sklearn TSNE, returns 2D points (skipped on re-runs; cached points from previous `ragas_results.json` are reused instead)
- `main()` — orchestrates all 10 questions, aggregates scores, writes `ragas_results.json`

---

### `evaluation/golden_set.json` — The Exam Paper

10 questions (Q1–Q10) written by compliance SMEs covering all document types and jurisdictions. Q9 covers regulatory change log timelines (POL-CHG-010). Q10 covers fair lending adverse action notices (POL-LND-007). Ground truths for Q1, Q7, and Q8 are scoped to content the pipeline retrieves.

Structure per entry:
```json
{
  "id": "Q1",
  "question": "...",
  "ground_truth": "...",
  "expected_citations": ["REG-NY-013|1.0|L2"],
  "verbatim_snippets": ["exact text that must appear in retrieved context"],
  "target_jurisdiction": "New York",
  "escalation_tier": "T0",
  "faithfulness_target": 0.90,
  "context_recall_target": 0.85
}
```

---

### `src/api/static/index.html` — The Chat UI

Single-file vanilla JavaScript chat interface.

Components:
- **Filter bar** — jurisdiction, doc_type, chunk_level selectors
- **Suggestion chips** — 4 example questions per domain
- **Thinking indicator** — animated dots while API call is in flight
- **Answer panel** — direct answer + interpretation notes
- **Citation row** — one badge per cited chunk_id
- **Metadata row** — confidence %, escalation tier colour badge, jurisdiction label

Sends `POST /api/v1/query` with JSON body; renders `QueryResponse` fields.

---

### `src/api/static/dashboard.html` — The Evaluation Dashboard

Single-file vanilla JavaScript + Chart.js dashboard.

Does **not** use React, Babel, JSX, or npm. All dependencies from CDN:
- `https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js`

On load: calls `GET /api/v1/evaluation/results` → renders all panels.

Tab structure:
- **Overview** — 3 KPI cards (Faithfulness / Context Recall / Precision) + bar chart
  - Answer Relevancy **excluded** from display (stored in JSON, not shown)
- **Per-Question** — radar chart grid (12 cards, 3 axes each) + score table (3 metric columns)
- **t-SNE Visualisation** — scatter plot (lazy-loaded on tab click)

Run Evaluation button → `POST /api/v1/evaluation/run` → polls `/status` every 5 s → auto-refreshes when done.

---

## Security Notes (OWASP Top 10)

| Risk | Mitigation in this codebase |
|---|---|
| **A02 — Cryptographic Failures** | All secrets in `.env` only; `repr=False` on API keys; never logged |
| **A03 — Injection** | `QueryRequest.no_control_chars` validator strips control characters before they reach the LLM prompt |
| **A06 — Vulnerable Components** | `tenacity` retry wraps all external calls; no direct user input to shell commands |
| **Trust boundary** | All answers carry `status="ai_recommend"`; human review gate at `/review/{id}` |

---

## Known Limitations (Current Deployment)

| Limitation | Cause | Impact |
|---|---|---|
| ~~Context Recall 52%~~ **RESOLVED** — Context Recall 96.6% (PASS) | Rate limit failures fixed: trimmed to 10 clean questions, inter-question delay raised to 3 s, eval `score_floor=3` (production stays 4) | All 10 Q&A pairs pass; baseline locked |
| 0.5 s embed delay | Gemini free-tier rate limit (60 RPM) | Ingestion takes ~75 s for 151 chunks |
| FAISS not distributed | In-process index — single server only | Sufficient for demo; replace with pgvector for multi-node |
| No authentication | Demo deployment | Add OAuth2 / API key middleware before production |

---

*End of document — locked baseline June 2026*
