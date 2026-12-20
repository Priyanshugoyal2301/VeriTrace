# Architecture

```
static/index.html        Web UI (vanilla JS, same-origin API calls)
veritrace/
  orchestrator.py        VeriTrace facade: wires corpus + agents + audit,
                         routes tasks, audits every routing decision
  agents.py              SpecGuard · ScheduleSentry · SupplyChainEye ·
                         CommissioningCopilot · ProjectBrain
  retrieval.py           Incremental BM25 index; live documents searchable
                         immediately; results carry citations + snippets
  audit.py               SHA-256 hash-chained JSONL audit log with
                         tamper detection and location
  server.py              stdlib http.server REST API + UI, security gates
  security.py            API-key auth (constant-time), token-bucket limiter
  llm.py                 Optional Adaption/OpenAI-compatible rephrasing,
                         citation-coverage gated, off by default
  cli.py                 demo · ask · check · verify · serve
data/                    Seed spec corpus (12 specs) + documents (12)
samples/                 Worked-example submittal, schedule, supplier graph
tests/                   unittest suite (agents, retrieval, audit, security)
scripts/benchmark.py     Retrieval latency measurement
```

## Request flow (SpecGuard check)

1. `POST /agents/specguard/check` → rate limit → API-key gate (if set)
   → body size cap → strict JSON validation.
2. SpecGuard compares each parameter with the spec corpus. Missing
   parameters are findings, not passes.
3. Every finding is appended to the audit log; the response carries each
   finding's evidence hash plus the summary (`block_dispatch` when a
   critical spec fails).
4. `GET /audit/verify` recomputes the chain at any time.

## Request flow (ProjectBrain ask)

1. BM25 retrieval over the live corpus, top-3 citations with snippets.
2. Answer assembled extractively from cited snippets — or an explicit
   refusal when nothing is grounded.
3. Optional LLM layer may rephrase *only* the cited evidence; output
   that drops citations is discarded.
4. Question, grounded flag and citation ids are audit-logged.

## Why zero dependencies

Reproducibility is the research claim: anyone can clone and run the
exact code that produced the README's numbers, on any machine with
Python 3.10+, with no environment to break and no supply-chain surface.
The trade-off (lexical retrieval, in-memory corpus) is documented in
the README's Limitations and Roadmap.
