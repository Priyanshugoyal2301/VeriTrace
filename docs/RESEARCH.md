# Research notes — why VeriTrace is shaped the way it is

## The problem in the field

Data-centre construction is package-dense: electrical gear, cooling,
generators, switchgear, batteries and controls all move in parallel,
and a miss in one package moves the critical path. Submittals arrive
faster than manual document control can check them, and the documents
are interdependent — a generator submittal touches fuel design, air
permits, electrical coordination and commissioning scripts at once.
Acceptance standards (Uptime Tier, TIA-942, ASHRAE) are unforgiving.

Industry analysis of AI submittal review converges on three points,
which VeriTrace takes as design requirements:

1. **Exception detection, not automatic approval.** The system flags
   where a submittal conflicts with specifications, drawings, prior RFI
   responses or commissioning criteria. The reviewer still decides; the
   AI narrows the review set and highlights the evidence.
   → SpecGuard reports findings with severity; only critical failures
   block dispatch, and every finding is a flag for a human, not a verdict.
2. **Cite the source every time.** "This may be noncompliant" is not
   useful. The reviewer needs the spec, the threshold and the standard.
   → Every finding carries its citation (e.g. IEEE 519-2014); every
   ProjectBrain answer carries document citations or refuses.
3. **Schedule risk belongs inside the review.** A submittal issue is
   more urgent when the equipment sits on the critical path.
   → ScheduleSentry and SupplyChainEye sit next to SpecGuard in the
   same system, sharing one audit log.

## The trust problem in RAG

Enterprise RAG governance research makes the complementary point: a
deployed RAG system without governance is a liability. The controls
that matter are citation tracing (each claim traced to its source),
abstention (saying "not in the corpus" instead of guessing), answer
receipts (replay an answer later with its question, citations and
grounding), and a tamper-evident audit chain (hash-chained events with
a verify endpoint that locates any break).

VeriTrace implements the prototype-scale version of each:

| Control | Implementation |
|---|---|
| Citation tracing | BM25 results carry doc id, title, source, score, snippet |
| Abstention | Ungrounded questions get an explicit refusal (tested) |
| Answer receipts | Every ask/check returns an `evidence_hash` into the audit log |
| Tamper evidence | SHA-256 hash-chained JSONL; edit/delete/reorder detected and located (tested) |
| Human decision | Findings are flags with severity; dispatch block only on critical |

## Research question

Can citation grounding plus a tamper-evident audit trail make
multi-agent retrieval trustworthy enough for compliance-heavy
engineering workflows — where a wrong answer ships non-compliant
equipment to site — without giving up interactive latency?

## What would falsify the approach

- Reviewers ignoring flags because precision is too low (measure:
  flag acceptance rate on real submittal packages).
- Citation snippets that don't actually support the answer (measure:
  claim-level citation accuracy on a labelled question set).
- Audit verification too slow or too opaque to use in a dispute
  (measure: verify time at 10⁵ entries; current design is O(n) SHA-256).

## References (background reading)

- Build.inc — AI submittal review / document control for data-centre
  construction (exception detection, package-aware review, cite the source).
- Korus — AI submittal review as a completeness pre-check, not an approval.
- Enterprise RAG governance literature — citation tracing, abstention,
  answer receipts, hash-chained audit logs with verify endpoints.
- Standards cited by the seed corpus: Uptime Institute Tier topology,
  TIA-942-C, IEEE 519-2014, NFPA 110, ASHRAE TC 9.9, NEC 210.20(A).
