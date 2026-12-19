# Reflections — Focused Production Implementation Plan (6-Hour Hackathon)

**Product:** **Reflections** — An honest, evidence-grounded GenAI annual reckoning assistant for individuals and teams. Built with ruthless focus: **3 museum-grade surfaces** instead of 8 scattered tabs, engineered to satisfy every requirement of the prompt while feeling unmistakably authored and premium in a 3-minute jury demo.

**Stack:** Python 3.11.9, FastAPI, LangGraph, SQLAlchemy 2.0 (async), Alembic, PostgreSQL 16 + `pgvector` (Neon), Next.js 16 (App Router), React 19, TypeScript (strict), Tailwind CSS v4, Zustand, TanStack Query, `framer-motion`. *(No Redis, no bloated chart libraries—pure editorial precision).*

**Deployment ($0 Verified Dec 2026):** Single GitHub Monorepo → **Vercel Hobby** (`frontend/`) + **Render Free Web Service** (`backend/`) + **Neon Free PostgreSQL** (`pgvector`).

---

## 1. The Steve Jobs Product Architecture (3 Surfaces Only)

Every feature in the prompt maps cleanly into one continuous, zero-clutter flow: **`Ledger → Reckoning Desk → Plan & Monograph`**.

| Surface | Route | What Lives Here | Why It Wins the Jury |
| :--- | :--- | :--- | :--- |
| **1. The Ledger** | `/` | Multi-file upload (`.ics`, `.csv`, `.md`, `.txt`, `.pdf`), inline **Private Lock** toggles, Redacted Terms, and a ruled **12-Month Coverage & Silence Strip**. | Proves messy heterogeneous data + privacy controls in 15 seconds. |
| **2. The Reckoning Desk *(Hero)*** | `/reckoning` | **Unified 3-Zone Workspace:** (1) **Findings Register** (Patterns, Turning Points, Blind Spots) with inline **Challenge Tension Panel** (`Record ↔ Your Pushback`), (2) **"Ask Anything" Memorandum Bar** (*"Which months drained me most, and why?"*), and (3) Fixed Right-Hand **Evidence Inspector** showing exact `[EV-XXX]` source excerpts. | The jury never loses context jumping between tabs—they see evidence, challenge an AI conclusion live, and watch it revise (or hold firm) in one frame. |
| **3. Plan & Monograph** | `/monograph` | Two clean tabs on one closing surface: **Year-Ahead Plan** (`Keep / Stop / Change` + capacity guardrails + `FIRST DECISIVE MOVE`) and **Annual Monograph** (Vellum `#EDE7DB` shareable story + **Privacy Audit Stamp** + live `/s/[slug]` link). | Delivers the emotional payoff: honest reflection turned into action and a provably private shareable artifact. |
| *Auth & Public Share* | `/login`, `/s/[slug]` | Real JWT Register/Login + 1-click **Open Demo Workspace** (Personal 2026 & Team 2026); clean public read-only monograph at `/s/[slug]`. | Production-grade auth + real shareable URL judges can open on their own phones. |

---

## 2. Monorepo Structure & $0 Deployment Safeguards

```text
reflections/
├── render.yaml                     # Render Free Web Service blueprint (backend/)
├── backend/
│   ├── requirements.txt            # FastAPI, LangGraph, icalendar, recurring-ical-events, etc.
│   ├── alembic/                    # Migrations (enables pgvector extension)
│   └── app/
│       ├── main.py                 # FastAPI app, CORS, /health, router mounts
│       ├── core/
│       │   ├── config.py           # Pydantic settings (.env)
│       │   ├── database.py         # Async SQLAlchemy (Neon SSL + pool_pre_ping)
│       │   ├── security.py         # Real JWT (Bearer) + bcrypt password hashing
│       │   ├── llm_router.py       # Verified Dec 2026 free-tier Task-Split Router
│       │   └── voice.py            # Anti-sycophancy philosophical Voice Constitution
│       ├── models/                 # users, workspaces, sources, evidence_atoms,
│       │                           # monthly_telemetry, findings, finding_revisions,
│       │                           # qa_messages, year_plans, stories
│       ├── services/
│       │   ├── ingestion.py        # In-memory parsers (.ics, .csv, .md, .txt, .pdf, .docx)
│       │   ├── telemetry.py        # Deterministic SQL monthly rollups + silence-gap detector
│       │   ├── privacy.py          # 2-Layer Privacy Firewall + Post-Gen Audit Receipt
│       │   └── seed_demo.py        # Seeds Personal 2026 + Engineering Team 2026 workspaces
│       ├── graphs/
│       │   ├── reckoning_graph.py  # Telemetry -> Patterns, Turning Points & Blind Spots
│       │   ├── challenge_graph.py  # Dialectical Challenge + Hybrid SQL/Vector Q&A
│       │   └── output_graph.py     # Anti-Resolution Plan + Privacy-Hardened Monograph
│       └── api/v1/                 # auth, workspaces, sources, findings, qa, outputs, public
└── frontend/
    └── src/
        ├── app/
        │   ├── globals.css         # Exact Design_2.md tokens (#101211, #EDE7DB, #CF4D3C)
        │   ├── layout.tsx          # Lora, Inter, Geist Mono + Minimal 3-Item Top/Left Nav
        │   ├── login/page.tsx      # Real Auth + 1-Click Demo Workspace
        │   ├── page.tsx            # Surface 1: The Ledger
        │   ├── reckoning/page.tsx  # Surface 2: The Reckoning Desk (Hero)
        │   ├── monograph/page.tsx  # Surface 3: Year-Ahead Plan & Annual Monograph
        │   └── s/[slug]/page.tsx   # Public Read-Only Shareable Story (no auth)
        └── components/             # Ruled register, inline tension panel, vellum sheet, evidence rail
```

### Zero-Cost Cloud Safeguards (Vercel + Render + Neon)
1. **Neon SSL & Cold Wake:** Use `ssl="require"` for `asyncpg` and `pool_pre_ping=True` (Neon scales to zero after 5 min idle).
2. **Render Ephemeral Disk:** Never write uploaded files to disk—parse strictly in memory (`BytesIO`) and persist normalized `EvidenceAtom` rows in Neon Postgres.
3. **Cross-Origin Auth:** Use `Authorization: Bearer <jwt>` + explicit `CORS_ORIGINS` (`http://localhost:3000` and `https://*.vercel.app`) so Vercel ↔ Render never hits third-party cookie blocks.
4. **Render Cold Start:** Hit `https://<render-app>.onrender.com/health` 2 minutes before stepping up to the jury.

---

## 3. Verified Free-Tier LLM Router & Voice Constitution

### Task-Split Model Routing (Existing Free Keys)
* **`prose` tier** *(Reckoning Synthesis, Dialectical Challenge, Year Plan, Annual Monograph)*:
  * **Primary:** Groq `openai/gpt-oss-120b` (feed pre-aggregated `MonthlyTelemetry` + top cited `EvidenceAtoms` to stay well under Groq's 8K TPM cap).
  * **Fallback:** Google `gemini-3.5-flash-lite` (15 RPM, wide context window).
* **`context` tier** *(Multi-month "Ask Anything" Q&A, narrative chunk tagging)*:
  * **Primary:** Google `gemini-3.5-flash-lite` → **Fallback:** Groq `openai/gpt-oss-120b`.
* **`utility` tier** *(CSV schema auto-mapper, citation verifier)*:
  * **Primary:** Groq `openai/gpt-oss-20b` (`reasoning_effort="low"`) → **Fallback:** Google `gemini-3.5-flash-lite`.
* **`embeddings`:** Google `gemini-embedding-001` (`768` dims) via `langchain-google-genai`.

### The Anti-Sycophancy Voice Constitution (`app/core/voice.py`)
Inject into every generative prompt:
* **Tone:** Wise, calm, observant, respectful, and unflinchingly honest—like a philosophical advisor reviewing a ledger, never a cheerleader or therapist.
* **Banned Clichés:** Strictly forbid *"incredible journey," "you crushed it," "growth mindset," "proud of you," "amazing year," "game-changer,"* and exclamation marks.
* **Epistemic Discipline:** State observation before interpretation. Every claim must cite `[EV-XXX]` atom IDs. When data is sparse or missing, state plainly what the record *cannot* prove.
* **Mandatory Pydantic Fields:** Every Finding and Q&A Memorandum must output `evidence_strength` (`"STRONG" | "MODERATE" | "THIN"`) and `epistemic_caveat`.

---

## 4. PostgreSQL + `pgvector` Schema (Neon)

1. **`users`**: `id (UUID)`, `email (UNIQUE)`, `password_hash`, `full_name`, `created_at`.
2. **`workspaces`**: `id`, `user_id (FK)`, `title`, `mode ('PERSONAL' | 'TEAM')`, `year (int default 2026)`, `redacted_terms (JSONB: string[])`, `status ('EMPTY' | 'PROCESSING' | 'READY')`, `created_at`.
3. **`sources`**: `id`, `workspace_id (FK)`, `filename`, `source_type ('JOURNAL' | 'CALENDAR' | 'CSV' | 'LOG' | 'RETRO')`, `is_private (bool default false)`, `atom_count (int)`, `created_at`.
4. **`evidence_atoms`**: `id`, `workspace_id (FK)`, `source_id (FK)`, `ref_code ('EV-001')`, `modality ('NARRATIVE' | 'CALENDAR_EVENT' | 'QUANTITATIVE_ROW')`, `occurred_at (timestamptz)`, `month_key ('2026-08')`, `content (text)`, `numeric_value (float nullable)`, `category (varchar nullable)`, `metadata (JSONB)`, `is_private (bool default false)`, `embedding vector(768)`.
5. **`monthly_telemetry`**: `id`, `workspace_id (FK)`, `month_key`, `total_atoms (int)`, `narrative_count (int)`, `meeting_hours (float)`, `after_hours_events (int)`, `total_spend (float)`, `silence_gap_days (int)`, `is_thin_evidence (bool)`, `metrics_json (JSONB)`.
6. **`findings`**: `id`, `workspace_id (FK)`, `kind ('PATTERN' | 'TURNING_POINT' | 'BLIND_SPOT')`, `title`, `thesis (text)`, `evidence_strength ('STRONG' | 'MODERATE' | 'THIN')`, `epistemic_caveat (text)`, `cited_atom_ids (JSONB)`, `status ('PROPOSED' | 'ACCEPTED' | 'CHALLENGED' | 'REVISED' | 'DISMISSED')`, `version (int default 1)`, `contains_private_evidence (bool)`, `updated_at`.
7. **`finding_revisions`**: `id`, `finding_id (FK)`, `version (int)`, `user_challenge (text)`, `assistant_response (text)`, `previous_thesis (text)`, `new_thesis (text)`, `outcome ('REVISED' | 'HELD_GROUND' | 'DISMISSED')`, `created_at`.
8. **`qa_messages`**: `id`, `workspace_id (FK)`, `role ('USER' | 'ASSISTANT')`, `content (text)`, `citations (JSONB)`, `evidence_strength (varchar nullable)`, `created_at`.
9. **`year_plans`**: `id`, `workspace_id (FK)`, `commitments (JSONB: {keep[], stop[], change[]})`, `guardrails (JSONB: {metric, threshold, trigger_action}[])`, `first_decisive_move (JSONB)`, `is_stale (bool default false)`, `updated_at`.
10. **`stories`**: `id`, `workspace_id (FK)`, `slug (UNIQUE)`, `audience ('PUBLIC' | 'CLOSE_CIRCLE' | 'TEAM')`, `title`, `markdown_body (text)`, `is_published (bool default false)`, `privacy_audit (JSONB: {excluded_sources, excluded_atoms, redacted_terms_blocked, leaks_detected})`, `is_stale (bool default false)`, `updated_at`.

---

## 5. Core Engines & LangGraph Workflows

* **Ingestion & Telemetry (`services/ingestion.py`, `telemetry.py`):**
  * `.ics` expanded via `icalendar` + `recurring-ical-events` (exact meeting hours + after-hours/weekend flags).
  * Arbitrary `.csv` auto-mapped via 1 `utility` call on headers + 5 rows, then parsed deterministically in Python.
  * `.md`/`.txt`/`.pdf`/`.docx` chunked by date/section and embedded via `gemini-embedding-001`.
  * Deterministic 12-month SQL rollup flags months with `< 3` atoms as `is_thin_evidence = True` and records `silence_gap_days`.
* **`reckoning_graph.py`:** Loads 12-month telemetry + high-signal atoms + silence gaps → `prose` tier generates 3–4 Patterns, 2–3 Turning Points, and 2–3 Blind Spots → deterministic verifier validates every `cited_atom_id`, computes `contains_private_evidence`, and enforces `THIN` labels.
* **`challenge_graph.py`:**
  * **Dialectical Challenge:** Weighs user pushback against cited atoms. Genuine off-record context → `REVISED` (updates thesis, bumps version, marks Plan & Story `is_stale = True`). Direct contradiction of hard calendar/spend evidence → `HELD_GROUND` with respectful counterpoint.
  * **Ask Anything (Hybrid Q&A):** Runs deterministic SQL over `monthly_telemetry` + `pgvector` similarity search over `evidence_atoms` → `context` tier outputs a structured Memorandum (conclusion first, `[EV-XXX]` citations, plain thin-evidence caveat).
* **`output_graph.py` + 2-Layer Privacy Firewall:**
  * **Year-Ahead Plan:** Grounded `Keep / Stop / Change` commitments linked to `finding_id`, historical capacity guardrails, and one `FIRST DECISIVE MOVE`.
  * **Privacy-Hardened Story:** Layer 1 (SQL) strictly excludes `is_private = TRUE` sources/atoms, `contains_private_evidence = TRUE` findings, and `redacted_terms` *before* the prompt. Layer 2 (Regex Audit) scans the generated essay and emits a verifiable `privacy_audit` receipt.

---

## 6. Exact `Design_2.md` Editorial System (Zero Color Changes)

Preserve `Design_2.md` **verbatim**: `#101211` (`--ink`), `#171918` (`--ink-raised`), `#1B1D1A` (`--ink-soft`), `#EDE7DB` (`--vellum`), `#F3EDE2` (`--paper`), `#CF4D3C` (`--seal`), `Lora` + `Inter` + `Geist Mono`, square `0px`/`2px` corners, crisp `1px` rules, zero neon glows, zero rounded card grids.

* **Navigation:** A single quiet header/rail with only 3 destinations (`01 / LEDGER`, `02 / RECKONING`, `03 / MONOGRAPH`) plus a subtle workspace switcher (`Personal 2026` / `Team 2026`).
* **The Hero Detail (`/reckoning`):** Clicking **"Challenge"** on any Finding smoothly expands the `Design_2.md` **Tension Panel** directly beneath that row (`What the record shows  ↔  Your challenge`). Clicking any `[EV-XXX]` badge opens the exact raw source passage in the fixed right-hand **Evidence Inspector** rail.

---

## 7. Focused 6-Hour Execution Schedule (For Gemini Hydrogen / Helium)

* **Hour 1 — Foundation, Auth & Seeded Demo Workspaces:**
  * Monorepo (`backend/`, `frontend/`, `render.yaml`), Neon Postgres + Alembic migration (`pgvector`), real JWT Auth (`/auth/register`, `/auth/login`, `/auth/me`), `llm_router.py`, `voice.py`, and `seed_demo.py` (pre-seeding **Personal 2026** and **Engineering Team 2026** with rich journals, calendar spikes, expenses, 1 intentionally silent month, and 2 private entries).
  * Next.js 16 `layout.tsx` (`Lora`, `Inter`, `Geist Mono`), `globals.css` (`Design_2.md` tokens), Auth store, and `/login`.
* **Hour 2 — Ingestion Engine & Surface 1 (`/` The Ledger):**
  * In-memory `.ics`/`.csv`/`.md`/`.pdf` parsers + `monthly_telemetry` rollup + privacy lock endpoints.
  * Build `/` (The Ledger): drag-drop upload, inline Private Lock toggles, Redacted Terms, 12-Month Coverage Strip, and **`Run Reckoning →`**.
* **Hour 3 — Reckoning Engine & Surface 2 (`/reckoning` — Core Register + Inspector):**
  * Build `reckoning_graph.py` + citation/privacy verifier.
  * Build `/reckoning` with the Ruled Findings Register and clickable right-hand **Evidence Inspector** rail.
* **Hour 4 — Dialectical Challenge & "Ask Anything" inside Surface 2:**
  * Build `challenge_graph.py` (Dialectical Revision + Hybrid SQL/Vector Memorandum Q&A).
  * Wire the inline **Challenge Tension Panel** (with live version diff) and the **"Ask the Record"** Memorandum drawer directly into `/reckoning`.
* **Hour 5 — Plan, Privacy Firewall & Surface 3 (`/monograph` + `/s/[slug]`):**
  * Build `output_graph.py` + 2-Layer Privacy Firewall + public `/api/v1/public/stories/{slug}` endpoint.
  * Build `/monograph` (Year-Ahead Plan + Vellum Annual Monograph + Privacy Audit Stamp + Print-to-PDF) and the public `/s/[slug]` page.
* **Hour 6 — Deploy ($0 Cloud) & Jury Rehearsal:**
  * Push monorepo to GitHub → deploy `backend/` to **Render Free** (Neon `DATABASE_URL`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `JWT_SECRET`) → deploy `frontend/` to **Vercel Hobby** (`NEXT_PUBLIC_API_URL`).
  * Seed Neon, verify `/health`, and rehearse the 3-minute jury flow: *Ledger (lock 1 private journal) → Reckoning (inspect `[EV-XXX]` citation, challenge 1 Blind Spot live, ask "Which months drained me most?") → Monograph (show Year-Ahead Plan + Vellum Story with Privacy Audit Stamp + open `/s/[slug]`).*