# Reflections — Internal Product Design System

## Purpose

This document is the implementation guide for every **Reflections** surface—from the public entry cover and authentication screens to the Ledger, the Reckoning Desk, the Year-Ahead Plan, and the public Shareable Monograph. It ensures the product feels like one authored, honest editorial ledger rather than a collection of disconnected AI widgets.

The central idea is **honest reflection grounded in the record**. Reflections is not a cheerful "Spotify Wrapped" toy, a generic self-help app, or a decorative AI dashboard. It is a calm, unflinchingly truthful desk where a person or team brings the raw artifacts of their year, sees the patterns and blind spots the evidence actually supports, challenges conclusions where memory and record diverge, and leaves with a realistic plan and a provably private story.

Use this document when building or revising **The Ledger (`/ledger`)**, **The Reckoning Desk (`/reckoning`)**, **Plan & Monograph (`/monograph`)**, **Auth (`/login`, `/signup`)**, and **Public Share (`/s/[slug]`)**.

---

## 1. The design thesis

### What the interface should feel like

- Deliberate, editorial, wise, and professionally calm.
- Honest enough to surface contradictions and silence gaps; respectful enough to feel like a trusted confidant.
- Digital, but informed by the material culture of personal ledgers, marginalia, archival folders, ruled records, and printed monographs.
- Confident without looking luxurious for its own sake.
- Dense when examining evidence and telemetry; spacious when reading a thesis, challenging a conclusion, or reviewing the annual monograph.

### What it must not feel like

- A template library of identical rounded cards.
- A dark UI with random neon glows, gradients, or "AI sparkle" animations.
- A cheerful consumer wellness app full of confetti, streaks, and sycophantic praise.
- A generic chat application with a journal icon attached.
- A fake enterprise dashboard: excessive badges, artificial "live" counters, rainbow charts, and dashboard theatre.

### Product narrative

All three core surfaces participate in one continuous sequence:

```text
Record → Reckoning → Challenge → Plan & Monograph
```

Each screen should make its place in that sequence obvious within the first screenful.

---

## 2. Visual foundations

### Colour system

The palette has four jobs: establish atmosphere, establish readable working surfaces, show focus, and show status. It is intentionally narrow and preserved verbatim.

| Token | Value | Use |
|---|---:|---|
| `--ink` | `#101211` | Primary application background; near-black, not pure black. |
| `--ink-raised` | `#171918` | Main working panels, sidebars, and evidence inspector rails. |
| `--ink-soft` | `#1B1D1A` | Nested surfaces, challenge frames, secondary panels. |
| `--vellum` | `#EDE7DB` | Light editorial surfaces: the Annual Monograph, public share page (`/s/[slug]`), and print/PDF previews. |
| `--paper` | `#F3EDE2` | Primary light text and high-contrast text on dark surfaces. |
| `--seal` | `#CF4D3C` | The signature accent: primary actions, active state, blind spots, and decisive markers. |
| `--seal-light` | `#DF7568` | Accent text, hover states, active metadata, and inline italic emphasis. |
| `--seal-deep` | `#A33C2E` | Accent on vellum/light surfaces. |
| `--muted` | `rgba(243, 237, 226, .58)` | Supporting body copy and timestamps on dark backgrounds. |
| `--faint` | `rgba(243, 237, 226, .13)` | Crisp `1px` rules, dividers, inactive structure. |
| `--danger` | `#D85A51` | Destructive actions and private-lock warnings only. Keep visually separate from the brand seal when possible. |
| `--success` | `#91B987` | Verified/accepted state, passing privacy audit, and strong-evidence markers only. Do not turn it into a competing primary accent. |

**Rule:** Seal red is not a decoration. If everything is red, nothing is decisive. On a standard page, reserve it for one primary action, one active indicator, and only the most important emphasis (such as a Blind Spot kicker or active Challenge).

### Surface hierarchy

There are only three dark surface levels:

```text
Canvas      #101211   Page background
Raised      #171918   Primary work area / panel / inspector rail
Recessed    #1B1D1A   Nested controls, inner challenge frame, secondary context
```

Do not create a new shade for every card. Contrast should come primarily from layout, `1px` rules, spacing, and type hierarchy.

### Borders and shadows

- Default rule: `1px solid rgba(243, 237, 226, .13)`.
- Never use a soft blurred border as the main source of hierarchy.
- Use an offset shadow only for a featured editorial object, modal, monograph sheet, or active decision panel:

```css
box-shadow: 18px 20px 0 rgba(207, 77, 60, .68);
```

- Regular work panels use a very subtle depth shadow or none at all:

```css
box-shadow: 0 12px 32px rgba(0, 0, 0, .16);
```

- Use square corners by default. `0px` or `2px` radius is correct for the product. Save fully rounded shapes only for an avatar or a compact status dot.

---

## 3. Typography

### Type roles

| Role | Family | Purpose |
|---|---|---|
| Editorial display | `var(--font-serif)` / Lora | Major page statements, finding theses, monograph titles, and 2–3 key annual figures. |
| Interface sans | `var(--font-sans)` / Inter | Controls, body text, navigation, evidence excerpts, explanatory content. |
| Metadata mono | `var(--font-mono)` / Geist Mono | Kickers, `[EV-014]` citations, month keys, evidence strength labels, version numbers, and privacy audit stamps. |

### Display type

Use editorial type sparingly and with confidence. It should frame a meaningful idea, not label every card.

```css
.app-display {
  font-family: var(--font-serif), Georgia, serif;
  letter-spacing: -0.055em;
  line-height: 0.92;
}
```

Good examples:

- “An honest account of the year you actually lived.”
- “Where the record is silent, the system says so.”
- “Three patterns shaped your energy. Two remain unexamined.”

Avoid: `Welcome back, [name]`, `Dashboard`, `Your 2026 Wrapped!`, and other generic UI labels in display type.

### Metadata

Use metadata to give the interface archival precision, not to make it look technical.

```css
.app-kicker {
  font-family: var(--font-mono), monospace;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: .16em;
  line-height: 1;
  text-transform: uppercase;
}
```

Good examples:

```text
LEDGER / 2026 PERSONAL
BLIND SPOT / Q3 / STRONG EVIDENCE
CITATION / EV-042 · AUGUST CALENDAR
PRIVACY AUDIT / 12 EXCLUDED · 0 LEAKS
```

Do not use metadata labels simply because space is empty. A label must clarify the object below it.

---

## 4. Layout and spacing

### Grid

- Page canvas: maximum content width `1440px`.
- Desktop horizontal padding: `48px` to `96px`, depending on page complexity.
- **The Reckoning Desk (`/reckoning`):** Anchor to a calm, asymmetric two-or-three-zone desk: main Findings & Memorandum work surface on the left, fixed **Evidence Inspector** rail on the right.
- Do not centre every page. The workspace should feel like an active desk anchored to the left, while the **Annual Monograph** uses a centered, broad-margin reading column on `--vellum`.

### Spacing scale

Use a simple rhythm. Do not invent arbitrary gaps.

```text
4  / micro separation
8  / control internals
12 / dense list spacing
16 / normal control spacing
24 / panel interior rhythm
32 / local section separation
48 / section separation
72 / major page movement
96 / editorial hero separation
```

### Dense vs spacious

- **Spacious:** page opening, the entry cover (`/`), the Annual Monograph (`/monograph`, `/s/[slug]`), empty states, and high-stakes privacy controls.
- **Dense:** uploaded source registers, 12-month coverage strips, cited evidence excerpts, and revision histories.

---

## 5. Signature components

### A. Page opening

Every main surface starts with a page opening, not a generic title row.

```text
[SURFACE / WORKSPACE KICKER]
Meaningful page statement                         Primary action
One sentence explaining what happens here.
```

Example for The Ledger:

```text
01 / THE LEDGER · PERSONAL 2026
Bring the raw record of your year.
Upload calendars, journals, CSVs, or retrospectives. Lock anything private before synthesis.
                                                     Run Reckoning →
```

### B. The Interrogation Field ("Ask the Record")

For asking questions about the year, the input is a calm, rectangular raised surface—never a floating consumer chat bubble.

- Give it a clear metadata label: `ASK THE RECORD`.
- Put 2–3 quiet example questions below as muted text (*"Which months drained me most, and why?"*, *"Where did my calendar contradict my stated goals?"*).
- The submit action is `.seal-action`.

### C. The Findings Register Row

Each Pattern, Turning Point, or Blind Spot reads like a ruled archival entry—not a rounded card.

```text
BLIND SPOT / Q3 / STRONG EVIDENCE                 [Challenge]  [Accept]
August carried your highest meeting load—and your longest silence in the journal.
Cited: [EV-014] [EV-019] [EV-031] · Thin-evidence note: No expense data for August.
```

Use `1px solid var(--faint)` rules between rows. Clicking any `[EV-XXX]` opens the exact raw source excerpt in the right-hand **Evidence Inspector**.

### D. The Challenge Tension Panel (Inline)

When a user clicks **Challenge** on a Finding, two aligned rectangular panels expand directly beneath the row, separated by a narrow Evidence Strength rail:

```text
What the record shows     ↔     Your challenge / reality
Thesis + cited atoms            User pushback input + Submit Revision
```

If the user provides genuine off-record context, the finding revises (`v1 → v2`) with a visible before/after diff and marks downstream Plan/Monograph as `STALE`. If the user's memory contradicts hard evidence, the system respectfully holds ground and cites the exact atoms.

### E. The Working Monograph (Vellum Surface)

The shareable Year-in-Review Story must look like a printed essay, never a chat output.

- Rendered on `--vellum` (`#EDE7DB`) with `--ink` (`#101211`) serif typography and broad reading margins.
- Top narrow header carries the Audience tag (`PUBLIC` / `CLOSE CIRCLE` / `TEAM`), the **Privacy Audit Stamp** (`12 PRIVATE ENTRIES EXCLUDED · 0 LEAKS DETECTED`), and actions (`Publish Share Link`, `Export PDF`).

### F. First Decisive Move

The Year-Ahead Plan resolves toward a single focused commitment block—never a stack of generic self-help tips:

```text
FIRST DECISIVE MOVE
Audit recurring Tuesday/Thursday syncs before January 15 to reclaim 6 hours/week.
Grounded in: Finding #02 (Q3 Energy Drain)                  Mark Committed →
```

Use `--seal` on the left rule or key status—not on every line.

---

## 6. Surface blueprints (3 Core Surfaces + Public Share)

### 01 / The Ledger (`/ledger`)
**Question answered:** What raw evidence makes up this year, what is private, and where are the gaps?
- Drag-and-drop multi-file upload (`.ics`, `.csv`, `.md`, `.txt`, `.pdf`, `.docx`) + quick paste journal note.
- Ruled **Source Register** with inline `PRIVATE` lock toggle per source and a **Redacted Terms** input (e.g., specific names, medical/financial terms).
- **12-Month Coverage & Silence Strip:** A clean horizontal 12-month bar showing evidence density per month and flagging silent/thin months (`< 3` records) in muted/seal-bordered states.

### 02 / The Reckoning Desk (`/reckoning`) — *Hero Surface*
**Question answered:** What actually happened this year, what am I missing, and does it hold up when I push back?
- **Left/Main Zone:**
  - Filterable **Findings Register** (`ALL` / `PATTERNS` / `TURNING POINTS` / `BLIND SPOTS`).
  - Inline expandable **Challenge Tension Panel** with version history (`v1 → v2`).
  - Integrated **"Ask the Record"** Memorandum section: user question on top, structured AI memorandum below (conclusion first, concise reasoning, clickable `[EV-XXX]` citations, plain `THIN EVIDENCE` callout when applicable).
- **Right Rail (Fixed):** **Evidence Inspector** — displays the exact original excerpt, source filename, date, modality, and privacy lock toggle for whichever `[EV-XXX]` citation the user clicks.

### 03 / Plan & Monograph (`/monograph`) + Public Share (`/s/[slug]`)
**Question answered:** What will I realistically change next year, and what story can I safely share?
- Two clean tabs on one surface:
  1. **Year-Ahead Plan:** Grounded `Keep / Stop / Change` commitments linked to Finding IDs, capacity guardrails (*"If meeting load > 18h/wk for 2 weeks, cut recurring syncs"*), and the single `FIRST DECISIVE MOVE` panel.
  2. **Annual Monograph:** Audience selector (`Public`, `Close Circle`, `Team`), `.paper-panel` (`--vellum`) editorial essay, verifiable **Privacy Audit Stamp**, `Copy Public Link (/s/[slug])`, and `Print / Export PDF`.
- **`/s/[slug]`:** Clean, unauthenticated vellum reading page with zero workspace chrome and zero private data ever exposed.

---

## 7. Interaction principles

### Animate work, not decoration

Good motion demonstrates something useful:
- The Challenge Tension Panel unfolds smoothly beneath the selected Finding.
- The Evidence Inspector highlights and scrolls to the exact cited excerpt when `[EV-XXX]` is clicked.
- A revised thesis transitions cleanly from `v1` to `v2`.

Avoid: permanently pulsing dots, floating cards, confetti, shimmer placeholders after load, and hover effects that shift layout.

### Motion settings

- Standard entrance: `opacity 0 → 1`, `y: 10 → 0`, duration `200–350ms`.
- Entry cover (`/`) hero entrance: up to `600ms`.
- Respect `prefers-reduced-motion`.

### Feedback states

- **Loading:** Ruled editorial skeleton lines (never generic gray rounded boxes).
- **Success:** Quiet check + concrete status line (`Reckoning complete · 9 findings grounded in 142 atoms`). No confetti.
- **Error:** Explain what failed, what was preserved, and the next action.
- **Empty:** Frame the first useful action (*"Upload a calendar export or paste three journal entries to begin your ledger."*).

---

## 8. Removing vibe-coded residue

### Remove or reduce

- Multiple competing accent colours per page.
- Full-page radial glows, glassmorphism blur layers, and `rounded-xl`/`rounded-2xl` card grids.
- Gradient text used as a substitute for hierarchy.
- Repeated "AI-powered", "magical", "supercharge", "incredible journey", or "wrapped" language.
- Generic KPI tiles detached from an observation or decision.

### Replace with

| Old pattern | Better replacement |
|---|---|
| Rounded feature card | Ruled register row with kicker, serif thesis, citations, and inline action. |
| Soft glass panel | `--ink-raised` surface with crisp `1px solid var(--faint)` rule. |
| Gradient headline | Lora serif display headline with one `--seal-light` italic phrase. |
| Floating AI sparkle | Concrete state line: `Grounded in 4 atoms · Strong evidence`. |
| Cheerleader summary | Honest observation + `What this record cannot prove` caveat. |
| Rainbow badges | `--seal` for focus/blind spots; muted neutral states; `--success` only for verified/accepted. |

---

## 9. Implementation utilities (`globals.css`)

```css
:root {
  --ink: #101211;
  --ink-raised: #171918;
  --ink-soft: #1b1d1a;
  --vellum: #ede7db;
  --paper: #f3ede2;
  --seal: #cf4d3c;
  --seal-light: #df7568;
  --seal-deep: #a33c2e;
  --line: rgba(243, 237, 226, .13);
  --muted: rgba(243, 237, 226, .58);
  --danger: #d85a51;
  --success: #91b987;
}

.product-panel {
  background: var(--ink-raised);
  border: 1px solid var(--line);
  border-radius: 0;
}

.editorial-panel {
  background: var(--ink-soft);
  border: 1px solid var(--line);
  border-radius: 0;
  box-shadow: 18px 20px 0 rgba(207, 77, 60, .68);
}

.paper-panel {
  background: var(--vellum);
  color: var(--ink);
  border-radius: 0;
}

.seal-action {
  background: var(--seal);
  color: #fffaf0;
  border: 0;
  border-radius: 0;
  font-family: var(--font-mono), monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: .12em;
  padding: 14px 20px;
  text-transform: uppercase;
  transition: background 150ms ease, transform 150ms ease;
}

.seal-action:hover {
  background: var(--seal-light);
  transform: translateY(-2px);
}
```

### Accessibility non-negotiables

- Never convey status (evidence strength, privacy lock, revision outcome) through colour alone—always pair with monospace text labels.
- Maintain readable contrast on dark surfaces, especially muted body copy.
- Provide visible keyboard focus states using `--seal`.
- Preserve generous line-height and readable type size in the Evidence Inspector and Annual Monograph.

---

## 10. Review checklist

Before calling any **Reflections** surface finished, ask:

1. Can a judge understand what this screen does in five seconds?
2. Is there only one visually dominant `.seal-action` per view?
3. Does every AI insight display clickable `[EV-XXX]` citations and an explicit evidence-strength label?
4. Are the colours doing semantic work, especially `--seal`?
5. Is the page a composition of ruled registers and vellum surfaces rather than rounded cards?
6. Have all generic AI clichés, glowing decorations, rainbow badges, and legal leftovers been removed?
7. Does it feel calm, honest, and unmistakable—even if all icons were removed?

---

## One-sentence north star

> **Reflections** should feel like a quiet, honest ledger: grounded enough to trust, sharp enough to challenge you, and private enough to tell the truth.