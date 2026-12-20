"""The five VeriTrace agents.

Carried over from AEGIS-EPC (multi-agent AI for data-centre EPC
construction) and rebuilt dependency-free so the whole system runs
anywhere Python runs:

- SpecGuard            rules check of vendor submittals against specs
- ScheduleSentry       schedule slip-risk scoring
- SupplyChainEye       supplier-graph risk propagation
- CommissioningCopilot test-sequence generation from specs
- ProjectBrain         citation-grounded Q&A over project documents

Every agent writes its decision to the shared AuditLog and returns the
evidence hash of that entry, so any result can be traced and replayed.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .audit import AuditLog
from .retrieval import BM25Index


# ---------------------------------------------------------------- SpecGuard
@dataclass
class Spec:
    spec_id: str
    equipment: str
    parameter: str
    operator: str  # ">=" or "<="
    threshold: float
    unit: str
    severity: str  # "critical" | "major" | "minor"
    citation: str

    @classmethod
    def from_dict(cls, raw: dict) -> "Spec":
        return cls(**raw)

    def check(self, value: float) -> bool:
        if self.operator == ">=":
            return value >= self.threshold
        if self.operator == "<=":
            return value <= self.threshold
        raise ValueError(f"unsupported operator {self.operator!r}")


class SpecGuard:
    """Checks a vendor submittal's parameters against the spec corpus."""

    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit
        self._specs: list[Spec] = []

    def load_specs(self, specs: list[dict]) -> int:
        self._specs = [Spec.from_dict(s) for s in specs]
        self.audit.append("specguard.load_specs", {"count": len(self._specs)})
        return len(self._specs)

    @property
    def specs(self) -> list[Spec]:
        return list(self._specs)

    def check(self, submittal: dict) -> dict:
        for required in ("submittal_id", "equipment_tag", "vendor",
                         "received_on", "parameters"):
            if required not in submittal:
                raise ValueError(f"submittal missing required field: {required}")
        equipment = submittal["equipment_tag"].split("-")[0]
        findings = []
        for spec in self._specs:
            if spec.equipment != equipment:
                continue
            if spec.parameter not in submittal["parameters"]:
                status, value = "missing", None
            else:
                value = submittal["parameters"][spec.parameter]
                status = "pass" if spec.check(value) else "fail"
            finding = {
                "spec_id": spec.spec_id,
                "parameter": spec.parameter,
                "requirement": f"{spec.operator} {spec.threshold:g} {spec.unit}",
                "submitted": value,
                "status": status,
                "severity": spec.severity if status != "pass" else None,
                "citation": spec.citation,
            }
            entry = self.audit.append("specguard.finding", {
                "submittal_id": submittal["submittal_id"], **finding})
            finding["evidence_hash"] = entry["hash"]
            findings.append(finding)
        critical = sum(1 for f in findings
                       if f["status"] != "pass" and f["severity"] == "critical")
        summary = {
            "total": len(findings),
            "by_status": {
                s: sum(1 for f in findings if f["status"] == s)
                for s in ("pass", "fail", "missing")
                if any(f["status"] == s for f in findings)
            },
            "critical_failures": critical,
            "block_dispatch": critical > 0,
        }
        self.audit.append("specguard.summary", {
            "submittal_id": submittal["submittal_id"], **summary})
        return {"submittal_id": submittal["submittal_id"],
                "equipment_tag": submittal["equipment_tag"],
                "findings": findings, "summary": summary}


# ------------------------------------------------------------ ScheduleSentry
class ScheduleSentry:
    """Flags schedule activities at risk of slipping the critical path.

    Risk combines remaining float (days), percent complete vs planned,
    and procurement status of linked equipment. Deterministic and
    explainable: every flag lists the reasons that produced it.
    """

    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit

    def assess(self, activities: list[dict]) -> dict:
        assessed = []
        for act in activities:
            reasons, score = [], 0.0
            float_days = act.get("float_days", 0)
            if float_days <= 0:
                score += 0.5
                reasons.append("on the critical path (zero float)")
            elif float_days <= 5:
                score += 0.3
                reasons.append(f"low float ({float_days} days)")
            lag = act.get("planned_pct", 0) - act.get("actual_pct", 0)
            if lag > 20:
                score += 0.3
                reasons.append(f"{lag:.0f}% behind plan")
            elif lag > 10:
                score += 0.15
                reasons.append(f"{lag:.0f}% behind plan")
            if act.get("procurement") in ("delayed", "not_ordered"):
                score += 0.2
                reasons.append(f"procurement {act['procurement'].replace('_', ' ')}")
            score = min(score, 1.0)
            level = "high" if score >= 0.6 else "medium" if score >= 0.3 else "low"
            assessed.append({"activity": act["name"], "risk_score": round(score, 2),
                             "risk_level": level, "reasons": reasons})
        assessed.sort(key=lambda a: a["risk_score"], reverse=True)
        entry = self.audit.append("schedulesentry.assess",
                                  {"activities": len(activities),
                                   "high_risk": sum(1 for a in assessed
                                                    if a["risk_level"] == "high")})
        return {"activities": assessed, "evidence_hash": entry["hash"]}


# ------------------------------------------------------------- SupplyChainEye
class SupplyChainEye:
    """Propagates disruption risk through a multi-tier supplier graph.

    If a tier-2 supplier fails, every downstream equipment item that
    depends on it (transitively) is flagged with its dependency path,
    so alternates can be ranked before the delay reaches site.
    """

    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit

    def impact(self, graph: dict[str, list[str]], disrupted: str) -> dict:
        # graph: node -> nodes it depends on. Reverse it, then BFS out
        # from the disrupted node to everything that depends on it.
        dependents: dict[str, list[str]] = {}
        for node, deps in graph.items():
            for dep in deps:
                dependents.setdefault(dep, []).append(node)
        paths: dict[str, list[str]] = {disrupted: [disrupted]}
        queue = deque([disrupted])
        while queue:
            current = queue.popleft()
            for nxt in dependents.get(current, []):
                if nxt not in paths:
                    paths[nxt] = paths[current] + [nxt]
                    queue.append(nxt)
        affected = [{"node": node, "path": path, "hops": len(path) - 1}
                    for node, path in paths.items() if node != disrupted]
        affected.sort(key=lambda a: (a["hops"], a["node"]))
        entry = self.audit.append("supplychaineye.impact",
                                  {"disrupted": disrupted,
                                   "affected": len(affected)})
        return {"disrupted": disrupted, "affected": affected,
                "evidence_hash": entry["hash"]}


# -------------------------------------------------------- CommissioningCopilot
class CommissioningCopilot:
    """Turns spec requirements into an ordered commissioning test sequence."""

    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit

    def sequence(self, specs: list[Spec], equipment: str) -> dict:
        steps = []
        relevant = [s for s in specs if s.equipment == equipment]
        # Critical checks first: a critical failure stops the sequence.
        order = {"critical": 0, "major": 1, "minor": 2}
        for i, spec in enumerate(
                sorted(relevant, key=lambda s: order.get(s.severity, 3)), 1):
            steps.append({
                "step": i,
                "test": f"Verify {spec.parameter} {spec.operator} "
                        f"{spec.threshold:g} {spec.unit}",
                "spec_id": spec.spec_id,
                "severity": spec.severity,
                "citation": spec.citation,
                "on_fail": "halt sequence" if spec.severity == "critical"
                           else "record deviation, continue",
            })
        entry = self.audit.append("commissioning.sequence",
                                  {"equipment": equipment, "steps": len(steps)})
        return {"equipment": equipment, "steps": steps,
                "evidence_hash": entry["hash"]}


# ---------------------------------------------------------------- ProjectBrain
class ProjectBrain:
    """Extractive, citation-grounded Q&A over the project document corpus.

    The answer is assembled from retrieved snippets only, each with its
    citation. If nothing relevant is retrieved, it says so instead of
    inventing an answer — the grounding guarantee is the product.
    """

    def __init__(self, audit: AuditLog, index: BM25Index) -> None:
        self.audit = audit
        self.index = index

    def ask(self, question: str, top_k: int = 3) -> dict:
        citations = self.index.search(question, top_k=top_k)
        if citations:
            answer = " ".join(c.snippet.replace("…", "").strip()
                              for c in citations)
            grounded = True
        else:
            answer = ("No relevant document found in the corpus. "
                      "I will not guess — add the source document and ask again.")
            grounded = False
        entry = self.audit.append("projectbrain.ask", {
            "question": question, "grounded": grounded,
            "citations": [c.doc_id for c in citations]})
        return {"question": question, "answer": answer, "grounded": grounded,
                "citations": [c.to_dict() for c in citations],
                "evidence_hash": entry["hash"]}
