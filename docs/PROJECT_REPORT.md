# VeriTrace — project report

## What it is

VeriTrace is a compliance-review system for data-centre construction.
Vendors submit equipment data (a UPS, a generator, a cooling unit);
VeriTrace checks every submitted value against the project's spec
book, answers questions only from project documents with citations,
routes documents to the right discipline with a trained classifier,
watches schedule and supply-chain risk, sequences commissioning tests,
and records every decision in a tamper-evident log that anyone can
verify later.

Live demo: https://veritrace-c9mj.onrender.com

## The problem it solves

A data-centre build runs on thousands of pages nobody fully reads:
specifications, vendor submittals, RFIs, test reports. Three failure
modes repeat on every project:

1. **Exceptions slip through review.** A UPS ships with 8% input
   current distortion against a 5% limit because the deviation was
   buried in a submittal PDF. Found on site, it means rework, delay
   and a programme hit.
2. **Answers without sources.** "Why was this rejected?" needs a
   clause, not an opinion. Generic chatbots answer fluently and cite
   nothing, which is useless in a compliance dispute.
3. **Decisions that can't be replayed.** Months later, nobody can
   prove what was checked, against which spec version, or whether
   the record was edited.

Industry analysis of AI submittal review reaches the same conclusion:
the value is exception detection, not automatic approval — flag where
a submittal conflicts with the spec, cite the source every time, keep
the human as the decision-maker, and treat schedule risk as part of
the review. VeriTrace is built to exactly that shape
(see RESEARCH.md).

## How it works, page by page

- **Dashboard** — what the product does, an animated submittal check,
  live system statistics, and a plain-language tour of each agent.
- **SpecGuard** — pick equipment (UPS, generator, CRAH, PDU, battery),
  enter the vendor's numbers. Every parameter is compared with its
  requirement and standard (Uptime Tier III, IEEE 519-2014, TIA-942-C,
  NFPA 110, ASHRAE TC 9.9, NEC). Missing values are flagged, never
  quietly passed. A critical failure blocks dispatch.
- **ProjectBrain** — ask a question; the answer is assembled only from
  retrieved project documents, with citation cards and a relevance
  heatmap. If the corpus has no answer, it refuses instead of
  guessing. Documents you add become searchable immediately.
- **Schedule** — editable activity table; ScheduleSentry scores slip
  risk from float, progress lag and procurement status, with reasons
  and a risk heatmap.
- **Supply Chain** — supplier graph diagram; pick a disrupted node and
  SupplyChainEye traces every affected package with its dependency
  path.
- **Commissioning** — test sequence ordered critical-first; a critical
  failure halts the sequence.
- **Documents** — corpus browser with match highlighting, live document
  ingestion, and the discipline classifier.
- **Audit** — every decision in the hash-chained log; one click
  recomputes the chain and proves nothing was edited.
- **About** — research question, architecture, limitations, roadmap.

## Technical aspects

- **Zero third-party dependencies.** Python 3.10+ standard library
  only for the backend; vanilla HTML/CSS/JS frontend. No build step,
  no model download, no API key required. Clone and run.
- **Retrieval:** BM25 implemented from scratch with an incremental
  index — documents added at runtime are searchable immediately.
  Answers are extractive and citation-gated.
- **Agents:** five deterministic specialists (SpecGuard, ProjectBrain,
  ScheduleSentry, SupplyChainEye, CommissioningCopilot) behind an
  orchestrator that audits every routing decision. Deterministic
  where compliance demands it: the same submittal always produces the
  same findings.
- **Audit:** SHA-256 hash-chained JSONL log. Each entry carries the
  fingerprint of the previous one; editing, deleting or reordering
  history breaks the chain and verification locates the break.
- **Security:** optional API-key auth on writes (constant-time
  comparison), per-IP rate limiting, request-size caps, security
  headers (CSP, X-Frame-Options, nosniff), path-traversal guard on
  static files, XSS escaping on all rendered API output.
- **Adaption Labs LLM layer (live):** ProjectBrain answers are
  rephrased by Adaption's `qwen3.5-397b` model through
  `api.prod.adaptionlabs.ai/api/v1` (chat completions, Responses API
  fallback), gated by citation coverage — if the rephrasing drops
  citations, the extractive answer is used instead. Verified live
  2026-12-20: fluid cited answer, `/api/llm/status` last_error null.
  Account created through the 3SVK Season 4 referral (1,000 credits).
  The system remains fully functional without a key.
- **Deployment:** one Render web service serving API + frontend;
  Docker image included; health endpoint for platform checks.

## Machine learning: what is implemented, how it is trained

Two learned/statistical components, both implemented from scratch:

1. **Document classifier (trained ML model).** A multinomial Naive
   Bayes classifier routes incoming documents to one of six discipline
   categories: ups-electrical, generator, cooling, power-distribution,
   schedule-supply, compliance-audit.
   - *Training data:* `data/training.json` — 60 curated, labelled
     snippets (10 per category) written in the vocabulary of real
     submittals, RFIs and test reports.
   - *Training:* token counts per class with Laplace smoothing
     (alpha = 0.1, chosen by cross-validation), log-space scoring,
     softmax probabilities. Trains in milliseconds at startup.
   - *Evaluation:* leave-one-out cross-validation — each example is
     held out, the model retrained on the other 59, and tested on the
     held-out one. Measured accuracy: **65% (39/60)**. That is an
     honest small-data baseline, reported as measured, not rounded up.
     Bigrams were tried and rejected (58.3% — worse). The roadmap
     replaces this with a fine-tuned transformer once labelled project
     data exists; the interface (category + probabilities) stays.
2. **BM25 retrieval (statistical ranking).** Term-frequency/inverse-
   document-frequency scoring with length normalisation, implemented
   from scratch. Median query latency 0.057 ms, p95 0.108 ms over
   1,600 queries on the 12-document seed corpus (measured locally;
   seed-corpus scale, not a production claim).

What is deliberately *not* ML: spec checking, schedule risk scoring
and commissioning sequencing are explicit, auditable rules — in
compliance work, a reviewer must be able to see exactly why a finding
fired. ML is used where judgement under uncertainty is the task
(classification, ranking); rules where determinism is the requirement.

## Architecture

```
Browser (9 pages, vanilla JS, glass UI, heatmaps)
   │  JSON over HTTP, same origin
Python stdlib HTTP server (routing, auth, rate limit, headers)
   │
Orchestrator ── audits every decision ──► SHA-256 hash-chained log
   ├─ SpecGuard            rules vs spec corpus (12 specs, 5 equipment types)
   ├─ ProjectBrain         BM25 retrieval + extractive cited answers
   ├─ ScheduleSentry       deterministic slip-risk scoring
   ├─ SupplyChainEye       BFS impact tracing on supplier graph
   ├─ CommissioningCopilot critical-first test sequencing
   ├─ Naive Bayes          document discipline classification
   └─ LLM adapter (optional, citation-gated rephrasing)
Data: seed_specs.json · documents.json · training.json · samples/
```

## Verification

- **30 unit tests, all passing** — agents, retrieval, audit tamper
  detection, security, live ingestion, classifier (including measured
  cross-validation accuracy above 50% as a regression floor).
- Worked example verified end to end: UPS-A1 (runtime 12 min, THDi 8%,
  efficiency 96.5%) → 3 pass, 1 major fail cited to IEEE 519-2014,
  dispatch not blocked; runtime 8 min → critical fail, dispatch
  blocked.
- Every page, link target and API flow smoke-tested against the
  running server before release.

## Why it is a good project

- It solves a real, expensive problem in a specific industry, shaped
  by published research on submittal review and RAG governance rather
  than by demo appeal.
- It is honest engineering: deterministic where compliance requires
  it, ML where judgement is required, measured numbers with their
  limits stated, limitations documented instead of hidden.
- It runs anywhere with zero dependencies and deploys as one service —
  the barrier to trying it is one click.
- The audit chain makes it trustworthy in the way compliance work
  actually needs: not "the AI said so", but "recompute it yourself".

## Limitations and roadmap

Seed corpus is small (12 documents, 12 specs, 60 training examples);
classifier accuracy is a small-data baseline; audit log is a local
file, not yet a replicated store; no multi-user accounts yet.
Roadmap: PDF submittal ingestion with table extraction, transformer
classifier and embedding retrieval hybridised with BM25, Postgres
persistence, role-based review workflow with sign-off.

## Author

Priyanshu Goyal — B.Tech CSE (AI & ML), SRM Institute of Science and
Technology, Chennai (CGPA 9.59). Software Development Intern, DRDO
ISSA; Digital India Intern, NIC Delhi. Winner, Layer 4.0 and AGENTIC
VERSE hackathons; NASA Space Apps 2025 Global Nominee.
Team MahaDevs (ID 118), 3SVK National Research & Cloud Innovation
Challenge Season 4.
