"""Orchestrator: routes work to agents, audits every routing decision."""

from __future__ import annotations

import json
from pathlib import Path

from .agents import (CommissioningCopilot, ProjectBrain, ScheduleSentry,
                     SpecGuard, SupplyChainEye)
from .audit import AuditLog
from .ml import NaiveBayesClassifier, evaluate, load_training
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
        self._documents: dict[str, Document] = {}
        self._classifier: NaiveBayesClassifier | None = None
        self._training: list[dict] = []
        self._doc_counter = 0

    # ------------------------------------------------------------ bootstrap
    def load_seed_data(self) -> dict:
        specs = json.loads((self.data_dir / "seed_specs.json").read_text())
        docs = json.loads((self.data_dir / "documents.json").read_text())
        loaded_specs = self.specguard.load_specs(specs["specs"])
        loaded_docs = self.index.add_many(
            [Document(**d) for d in docs["documents"]])
        for d in docs["documents"]:
            self._documents[d["doc_id"]] = Document(**d)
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

    # ------------------------------------------------------------ documents
    def list_documents(self) -> list[dict]:
        return [{"doc_id": d.doc_id, "title": d.title, "source": d.source,
                 "text": d.text} for d in self._documents.values()]

    def add_document(self, title: str, source: str, text: str) -> dict:
        if not title.strip() or not text.strip():
            raise ValueError("title and text are required")
        self._doc_counter += 1
        doc_id = f"DOC-USER-{self._doc_counter:03d}"
        doc = Document(doc_id=doc_id, title=title.strip(),
                       source=source.strip() or "user upload", text=text.strip())
        self._documents[doc_id] = doc
        self.index.add(doc)  # live: searchable immediately
        self.audit.append("documents.add", {"doc_id": doc_id, "title": doc.title})
        return {"doc_id": doc_id, "documents": len(self._documents)}

    def list_specs(self) -> list[dict]:
        return [{"spec_id": s.spec_id, "equipment": s.equipment,
                 "parameter": s.parameter, "operator": s.operator,
                 "threshold": s.threshold, "unit": s.unit,
                 "severity": s.severity, "citation": s.citation}
                for s in self.specguard.specs]

    # ------------------------------------------------------------ classifier
    def classify(self, text: str) -> dict:
        if not text.strip():
            raise ValueError("text is required")
        if self._classifier is None:
            self._training = load_training(self.data_dir)
            self._classifier = NaiveBayesClassifier().fit(self._training)
        result = self._classifier.predict(text)
        result["model"] = "multinomial naive bayes (trained from scratch)"
        result["training_examples"] = len(self._training)
        entry = self.audit.append("ml.classify",
                                  {"category": result["category"],
                                   "confidence": result["confidence"]})
        result["evidence_hash"] = entry["hash"]
        return result

    def classifier_evaluation(self) -> dict:
        return evaluate(load_training(self.data_dir))

    def verify_audit(self) -> dict:
        return self.audit.verify()
