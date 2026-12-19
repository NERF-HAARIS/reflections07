# Reflections

> **Honest reflection grounded in the record.**
> An evidence-backed GenAI annual reckoning assistant for individuals and teams—turning raw calendars, journals, CSVs, project logs, and retrospectives into grounded insights, dialectical challenges, realistic plans, and provably private year-in-review monographs.

---

## 1. Problem Statement Alignment Matrix

| Requirement | Backend Endpoint(s) | Core Implementation | Frontend UI Route |
|---|---|---|---|
| **Personal & Team Year Workspaces** | `GET/POST /api/v1/workspaces`, `POST /api/v1/auth/demo` | `backend/app/api/v1/workspaces.py`, `backend/app/services/seed_demo.py` | `/` (Demo Login), `frontend/src/app/(workspace)/layout.tsx` |
| **Multi-Format Ingestion** (`.md`, `.txt`, `.ics`, `.csv`, `.pdf`, `.docx`, paste) | `POST /api/v1/workspaces/{id}/sources/upload`, `POST .../sources/note`, `GET .../sources/telemetry` | `backend/app/services/ingestion.py`, `backend/app/services/telemetry.py` | `/ledger` (`frontend/src/app/(workspace)/ledger/page.tsx`) |
| **Uncover Patterns, Turning Points & Blind Spots** (incl. silence gaps) | `POST /api/v1/workspaces/{id}/findings/run`, `GET .../findings` | `backend/app/graphs/reckoning_graph.py`, `backend/app/api/v1/findings.py` | `/reckoning` (`frontend/src/app/(workspace)/reckoning/page.tsx`) |
| **Evidence Grounding & Thin-Evidence Honesty** (`STRONG \| MODERATE \| THIN` + `epistemic_caveat`) | `GET /api/v1/workspaces/{id}/sources/evidence/{ref_code}`, `POST .../findings/run` | `backend/app/graphs/reckoning_graph.py` (`_verify_findings_node`), `backend/app/core/voice.py` | `/reckoning` (Clickable `[EV-XXX]` tags + fixed **Evidence Inspector**) |
| **Ask Anything Q&A** (SQL telemetry + `pgvector` semantic retrieval) | `POST /api/v1/workspaces/{id}/qa/ask`, `GET .../qa` | `backend/app/graphs/challenge_graph.py` (`run_hybrid_qa`), `backend/app/api/v1/qa.py` | `/reckoning` (**Ask the Record** Memorandum panel) |
| **Challenge & Reshape Conclusions** (`PROPOSED -> ACCEPTED \| CHALLENGED \| REVISED \| DISMISSED` + `STALE` flags) | `POST /api/v1/workspaces/{id}/findings/{fid}/challenge`, `PATCH .../findings/{fid}/status` | `backend/app/graphs/challenge_graph.py` (`run_dialectical_challenge`), `FindingRevision` | `/reckoning` (Inline **Challenge Tension Panel** with `v1 -> v2` diff) |
| **Realistic Year-Ahead Plan** (`Keep / Stop / Change`, guardrails, `finding_id`, `FIRST DECISIVE MOVE`) | `POST /api/v1/workspaces/{id}/outputs/plan/generate`, `PATCH .../plan/move` | `backend/app/graphs/output_graph.py` (`generate_year_plan_pipeline`), `backend/app/api/v1/outputs.py` | `/monograph` (**01 / Year-Ahead Plan** tab) |
| **Shareable Year-in-Review Story with Strict Privacy Exclusion** | `POST /api/v1/workspaces/{id}/outputs/story/generate`, `PATCH .../story/publish`, `GET /api/v1/public/stories/{slug}` | `backend/app/graphs/output_graph.py`, `backend/app/services/privacy.py`, `backend/app/api/v1/public.py` | `/monograph` (**02 / Annual Monograph** + Print/PDF) & `/s/[slug]` |

---

## 2. Architecture & Data Flow

```text
Raw Artifacts (.ics, .csv, .md, .txt, .pdf, .docx, pasted notes)
  │
  ▼  In-Memory Parsers (BytesIO, asyncio.to_thread, 10MB/2000-atom caps)
EvidenceAtoms (EV-001..EV-NNN + 768-dim gemini-embedding-001) ──► MonthlyTelemetry (SQL rollup + silence gaps)
  │
  ├──► LangGraph Reckoning Pipeline (prose_dialectic + deterministic verifier)
  │      └─► Findings (PATTERN / TURNING_POINT / BLIND_SPOT + evidence_strength + epistemic_caveat)
  │
  ├──► LangGraph Dialectical Challenge & Hybrid SQL/pgvector Q&A
  │      └─► FindingRevisions (v1 -> v2 + STALE propagation) & Cited Memoranda
  │
  └──► LangGraph Output Pipeline + 2-Layer Privacy Firewall
         ├─► YearPlan (Keep / Stop / Change linked to finding_id + Guardrails + First Decisive Move)
         └─► Monograph Story (Vellum /s/[slug] + Privacy Audit Receipt: 0 leaks)
```

- **Stack:** Next.js 16 (App Router), React 19, TypeScript (strict), Tailwind CSS v4, Zustand, TanStack Query, Framer Motion · FastAPI, LangGraph, SQLAlchemy 2.0 (async `asyncpg`), Alembic (`psycopg2`), PostgreSQL 16 + `pgvector` (Neon).
- **LLM Task-Split Router (`backend/app/core/llm_router.py` — Groq + Gemini only):**
  - `prose_dialectic`: Groq `openai/gpt-oss-120b` → fallback `gemini-3.5-flash-lite`
  - `long_context`: `gemini-3.5-flash-lite` → fallback Groq `openai/gpt-oss-120b`
  - `fast_util`: Groq `openai/gpt-oss-20b` (`reasoning_effort="low"`) → fallback `gemini-3.5-flash-lite`
  - `embeddings`: `gemini-embedding-001` (`768` dims)

---

## 3. Two-Layer Privacy Firewall

1. **Layer 1 — SQL Pre-Prompt Exclusion (`output_graph.py`):**
   - Queries strictly filter `EvidenceAtom.is_private == False` and `Finding.contains_private_evidence == False` directly in SQLAlchemy `WHERE` clauses *before* assembling any LLM prompt.
   - Redacted terms are scrubbed before prompt construction.
2. **Layer 2 — Post-Generation Regex Audit (`privacy.py`):**
   - Pre-compiled case-insensitive `re.escape` patterns scan the generated monograph against all workspace `redacted_terms` and private source snippets, masking any residual match and persisting a verifiable `privacy_audit` stamp (`excluded_sources`, `excluded_atoms`, `redacted_terms_blocked`, `leaks_detected`).

---

## 4. Security Controls

- **BOLA / IDOR Enforcement:** Every workspace-scoped endpoint verifies `Workspace.user_id == current_user.id` derived strictly from the signed JWT `sub` claim.
- **Public Route Isolation (`/s/[slug]`):** Only returns `is_published == True` stories; strips user IDs/emails and never queries or returns `EvidenceAtom` rows.
- **Cross-Origin Auth:** Stateless `Authorization: Bearer <jwt>` on all API calls + lightweight first-party `reflections_session` cookie solely for Next.js 16 `src/proxy.ts` redirects.
- **Production Secret Guard:** `Settings` fails fast at startup if `ENVIRONMENT=production` uses a weak or default `JWT_SECRET`.
- **Upload & Parser DoS Protection:** Chunked read cap (`10 MB`/file, max `10` files), filename sanitization, extension allow-list, `2000`-atom cap per file, and `.ics` recurrence expansion bounded to `[Jan 1, Dec 31]` of the workspace year.
- **Abuse & XSS Controls:** Sliding-window rate limiting on auth and LLM endpoints, max character caps on notes/challenges/questions, parameterized SQLAlchemy queries only, and zero `dangerouslySetInnerHTML` or raw HTML markdown rendering.

---

## 5. Efficiency & Data Structure Decisions

- **Async Event Loop Safety:** Sync CPU work (`bcrypt`, `pypdf`, `python-docx`, `icalendar` recurrence expansion, `csv` parsing) is offloaded via `asyncio.to_thread(...)`.
- **$O(1)$ Lookups & Pre-Compiled Regexes:** `dict`/`set`/`defaultdict` lookups for citation validation (`valid_refs`, `private_refs`), `finding_id` mapping, telemetry rollups, and frontend `Map` lookups (`telemetryByMonth`); regex patterns pre-compiled once outside loops.
- **Database & Vector Indexing:** Bulk `db.add_all(...)` atom inserts, batched embedding API calls, `selectinload(Finding.revisions)` to prevent N+1 queries, indexes on `workspace_id`, `month_key`, `occurred_at`, `is_private`, `status`, `slug`, plus `pgvector` HNSW cosine index (`ix_evidence_atoms_embedding_hnsw`).
- **Neon Serverless Resilience:** `pool_pre_ping=True`, `pool_recycle=240`, `sslmode`/`channel_binding` stripped for `asyncpg`.

---

## 6. Local Setup & Live Demo

### Backend (`backend/`)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # or source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill DATABASE_URL, DIRECT_DATABASE_URL, JWT_SECRET, GROQ_API_KEY, GEMINI_API_KEY
alembic upgrade head
python -m app.services.seed_demo
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend (`frontend/`)
```bash
cd frontend
npm install
cp .env.example .env.local  # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:3000` and click **Open Demo Workspace →** to explore both **Personal 2026** and **Engineering Team 2026**, or visit `http://localhost:3000/s/personal-2026-demo` for the public vellum monograph.
