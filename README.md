# VeriTrace — Auditable Multi-Agent Retrieval for Infrastructure Decisions

**Every answer carries citations. Every agent decision is hash-chained.
Nothing has to be taken on trust.**

Large infrastructure projects run on documents nobody can fully read —
specs, compliance rules, vendor submittals, RFIs, schedules. AI answers
over those documents are only useful if every claim traces to a source
and every agent decision can be replayed months later. VeriTrace is a
working answer to that problem: five specialised agents over a
citation-grounded retrieval core, with a tamper-evident SHA-256 audit
log underneath everything.

Built for the **3SVK National Research & Cloud Innovation Challenge
Season 4 (R28)** by **Team MahaDevs (ID 118)**, extending two of my earlier builds: **AEGIS-EPC**
(multi-agent AI for data-centre EPC construction) and **prism**
(streaming live RAG with citation-grounded answers).

> **Zero dependencies.** Python 3.10+ standard library only — no
> `pip install`, no model download, no API key. Clone and run.

**Live demo:** https://veritrace-c9mj.onrender.com (free tier — first
load after idle can take ~50 s) · **Pages:** Dashboard · ProjectBrain ·
SpecGuard · Schedule · Supply Chain · Commissioning · Documents ·
Audit · About

## Quickstart (30 seconds)

```bash
git clone https://github.com/Priyanshugoyal2301/VeriTrace
cd VeriTrace
python -m veritrace demo        # full worked example, end to end
python -m unittest discover -s tests   # 30 tests
```

Ask the corpus a question:

```bash
python -m veritrace ask "What is the THDi limit for the UPS and why does it matter?"
```

Or run the web UI + REST API (same service, open http://localhost:8080):

```bash
python -m veritrace serve --port 8080
curl -X POST localhost:8080/admin/load_specs \
  -H "Content-Type: application/json" -d @data/seed_specs.json
curl -X POST localhost:8080/agents/specguard/check \
  -H "Content-Type: application/json" -d @samples/ups_submittal.json
curl localhost:8080/audit/verify
```

## The worked example

A vendor submits UPS-A1: battery runtime 12 min, **THDi 8%**, efficiency
96.5%. SpecGuard checks it against the spec corpus
(`samples/ups_submittal.json`, measured output from `python -m veritrace demo`):

| Spec | Parameter | Requirement | Submitted | Result | Citation |
|---|---|---|---|---|---|
| SPEC-UPS-001 | battery_runtime_min | ≥ 10 min | 12 | ✅ pass | Uptime Tier III §C.2.3 |
| SPEC-UPS-002 | thdi_pct | ≤ 5 % | 8 | ❌ **fail (major)** | IEEE 519-2014 |
| SPEC-UPS-003 | efficiency_pct | ≥ 96 % | 96.5 | ✅ pass | TIA-942-C §5.4.2 |
| SPEC-UPS-004 | output_voltage_deviation_pct | ≤ 1 % | 0.8 | ✅ pass | IEC 62040-3 |

```json
{"total": 4, "by_status": {"pass": 3, "fail": 1},
 "critical_failures": 0, "block_dispatch": false}
```

Dispatch is not blocked — no *critical* failure — but the THDi deviation
is caught, cited, and hash-chained into the audit log before the
equipment reaches site. Drop runtime to 8 min and the critical spec
fails: `block_dispatch` becomes `true`. Ask ProjectBrain *why* the THDi
limit exists and it answers from the corpus with citations — or refuses
to answer if the corpus has nothing relevant. It does not guess.

## Architecture

```mermaid
flowchart TD
    U[Engineer / API / CLI] --> O[Orchestrator<br/>routes + audits every decision]
    O --> SG[SpecGuard<br/>submittal vs spec corpus]
    O --> SS[ScheduleSentry<br/>slip-risk scoring]
    O --> SC[SupplyChainEye<br/>supplier-graph impact]
    O --> CC[CommissioningCopilot<br/>test sequencing]
    O --> PB[ProjectBrain<br/>citation-grounded Q&A]
    PB --> R[BM25 retrieval core<br/>live documents, 3 citations/answer]
    SG & SS & SC & CC & PB --> A[(SHA-256 hash-chained<br/>audit log)]
    A --> V[verify: tampering<br/>detected + located]
```

| Agent | What it does |
|---|---|
| **SpecGuard** | Rules-checks vendor submittals against 12 seeded specs (UPS, generator, CRAH, PDU, battery). Missing parameters are flagged, never silently passed. Critical failures block dispatch. |
| **ScheduleSentry** | Scores slip risk from float, progress lag and procurement status — every flag lists its reasons. |
| **SupplyChainEye** | BFS impact propagation through the supplier graph: one tier-2 disruption → every affected package with its dependency path. |
| **CommissioningCopilot** | Turns specs into an ordered test sequence, critical checks first, halt-on-critical-fail. |
| **ProjectBrain** | Extractive Q&A over the document corpus. Answers are assembled from retrieved snippets with citations; ungrounded questions get an explicit refusal. |

## Design decisions

- **Grounding over fluency.** ProjectBrain is extractive by design: the
  answer *is* the cited evidence. An LLM layer can rephrase on top, but
  it can never invent a claim the corpus doesn't support.
- **Audit everything, hash-chain it.** Each entry stores the previous
  entry's SHA-256. Editing, deleting or reordering history breaks the
  chain, and `verify` reports the exact sequence number. Tested:
  tampering and deletion are both detected and located.
- **Live corpus.** The BM25 index updates incrementally — a document
  added mid-stream is searchable immediately, with document frequencies
  maintained in O(document), the prism streaming model in miniature.
- **Zero dependencies as a feature.** Judges, reviewers and site
  engineers run the exact code that produced the numbers below, with no
  environment to break. The REST API is `http.server`; the CLI is
  `argparse`; tests are `unittest`.

## Evidence (measured, reproducible)

| Claim | Measurement | Reproduce |
|---|---|---|
| Test suite | **30 tests, all passing** (agents, retrieval, audit tamper/deletion, persistence, auth, rate limiting) | `python -m unittest discover -s tests` |
| Retrieval latency | **median 0.057 ms, p95 0.108 ms** over 1,600 queries on the 12-document seed corpus | `python scripts/benchmark.py` |
| Worked example | 3 pass / 1 major THDi fail, `block_dispatch: false`, chain valid | `python -m veritrace demo` |
| Audit integrity | Silent edit and entry deletion both detected with location | `tests/test_retrieval_audit.py` |

Latency is measured on the small seed corpus on a laptop CPU — it proves
the retrieval path is not the bottleneck, not a production-scale claim.

## Research question

Can citation grounding plus a tamper-evident audit trail make
multi-agent retrieval trustworthy enough for compliance-heavy
engineering workflows — where a wrong answer ships non-compliant
equipment to site — without giving up interactive latency? VeriTrace is
the testbed: every design choice above exists so that question can be
answered with evidence instead of assertion.

## Security

API-key auth on write endpoints (`X-API-Key`, constant-time comparison),
per-IP rate limiting, 256 KB body cap, strict JSON validation, CSP and
hardening headers, non-root Docker image, and the hash-chained audit log
itself. Full threat model: [docs/SECURITY.md](docs/SECURITY.md).

## Deployment

One service serves UI + API; `render.yaml` and a `Dockerfile` are in the
repo. Render/Vercel/Supabase options and verification commands:
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Research
notes: [docs/RESEARCH.md](docs/RESEARCH.md) · Full project report:
[docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md).

**Adaption Labs integration (live in the demo).** ProjectBrain answers
are rephrased by Adaption's `qwen3.5-397b` model via
`https://api.prod.adaptionlabs.ai/api/v1` (chat completions, with the
Responses API as fallback), configured through `ADAPTION_API_KEY` /
`LLM_BASE_URL` / `LLM_MODEL`. The model may only rephrase cited
evidence, and output that drops citations is discarded in favour of
the extractive answer. `GET /api/llm/status` reports the live model
and last error. Without a key, answers stay extractive — the tested
path. Account created through the 3SVK Season 4 referral.

## Limitations (honest)

- Seed corpus is small and synthetic (12 specs, 12 documents); real
  deployment needs the project's actual spec/RFI corpus ingested.
- Retrieval is lexical BM25. Semantic embeddings (as in prism's hybrid
  BM25 + BGE + FAISS with reciprocal rank fusion) are the roadmap, kept
  out here to preserve zero-dependency reproducibility.
- ScheduleSentry is a deterministic scoring model, not a trained
  forecaster; its weights are explicit and auditable by design.
- No auth/RBAC, no multi-user concurrency control beyond a thread lock
  on audit appends. This is a research prototype, not production SaaS.

## Roadmap

1. Hybrid retrieval: BM25 + embeddings + reciprocal rank fusion (prism core).
2. ~~LLM rephrasing layer~~ — done: Adaption `qwen3.5-397b`, citation
   coverage checked before an answer is released.
3. PDF/DWG spec ingestion; Neo4j-backed supplier graph.
4. Cloud deployment (container + managed audit store with WORM retention).

## Author

**Priyanshu Goyal** — B.Tech CSE (AI & ML), SRM Institute of Science and
Technology, Chennai (CGPA 9.59). Software Development Intern, DRDO ISSA
(BlastScope: offline semantic search over 1,800+ pages of defence
documentation); Data Analytics Intern, National Informatics Centre
(NIC), Delhi. Winner, Layer 4.0 and AGENTIC VERSE; NASA Space Apps 2025
Global Nominee.

## License

MIT — see [LICENSE](LICENSE).
