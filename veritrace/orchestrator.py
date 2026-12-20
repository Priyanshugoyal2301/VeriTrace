"""Orchestrator: routes work to agents, audits every routing decision."""

from __future__ import annotations

import json
from pathlib import Path

from .agents import (CommissioningCopilot, ProjectBrain, ScheduleSentry,
                     SpecGuard, SupplyChainEye)
from .audit import AuditLog
from .retrieval import BM25Index, Document

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class VeriTrace:
    """One object wiring the corpus, the five agents and the audit log."""

    def __init__(self, audit_path: str | Path | None = None,
                 data_dir: str | Path = DATA_DIR) -> None:
        self.audit = AuditLog(audit_path)
        self.index = BM25Index()
        self.specguard = SpecGuard(self.audit)
        self.schedule_sentry = ScheduleSentry(self.audit)
        self.supply_chain_eye = SupplyChainEye(self.audit)
        self.commissioning = CommissioningCopilot(self.audit)
        self.brain = ProjectBrain(self.audit, self.index)
        self.data_dir = Path(data_dir)

    # ------------------------------------------------------------ bootstrap
    def load_seed_data(self) -> dict:
        specs = json.loads((self.data_dir / "seed_specs.json").read_text())
        docs = json.loads((self.data_dir / "documents.json").read_text())
        loaded_specs = self.specguard.load_specs(specs["specs"])
        loaded_docs = self.index.add_many(
            [Document(**d) for d in docs["documents"]])
        self.audit.append("veritrace.seed_loaded",
                          {"specs": loaded_specs, "documents": loaded_docs})
        return {"specs": loaded_specs, "documents": loaded_docs}

    # --------------------------------------------------------------- routing
    def route(self, task: dict) -> dict:
        """task = {"kind": ..., "payload": ...}; kind picks the agent."""
        kind, payload = task.get("kind"), task.get("payload", {})
        routes = {
            "check_submittal": lambda: self.specguard.check(payload),
            "assess_schedule": lambda: self.schedule_sentry.assess(payload),
            "supply_impact": lambda: self.supply_chain_eye.impact(
                payload["graph"], payload["disrupted"]),
            "commissioning": lambda: self.commissioning.sequence(
                self.specguard.specs, payload["equipment"]),
            "ask": lambda: self.brain.ask(payload["question"],
                                          payload.get("top_k", 3)),
        }
        if kind not in routes:
            raise ValueError(f"unknown task kind {kind!r}; "
                             f"expected one of {sorted(routes)}")
        self.audit.append("orchestrator.route", {"kind": kind})
        return {"kind": kind, "result": routes[kind]()}

    def verify_audit(self) -> dict:
        return self.audit.verify()
