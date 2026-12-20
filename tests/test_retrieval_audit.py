import copy
import unittest

from veritrace.audit import AuditLog
from veritrace.orchestrator import VeriTrace
from veritrace.retrieval import BM25Index, Document


class TestRetrieval(unittest.TestCase):
    def setUp(self):
        self.app = VeriTrace()
        self.app.load_seed_data()

    def test_thdi_question_cites_thdi_document(self):
        result = self.app.brain.ask("What is the THDi limit for the UPS?")
        self.assertTrue(result["grounded"])
        self.assertEqual(result["citations"][0]["doc_id"], "DOC-UPS-THDI")
        self.assertIn("5 percent", result["citations"][0]["snippet"])

    def test_three_citations_by_default(self):
        result = self.app.brain.ask("generator start time and fuel autonomy")
        self.assertLessEqual(len(result["citations"]), 3)
        self.assertGreaterEqual(len(result["citations"]), 1)

    def test_ungrounded_question_refuses_to_guess(self):
        result = self.app.brain.ask("zebra quantum banana helicopter")
        self.assertFalse(result["grounded"])
        self.assertEqual(result["citations"], [])
        self.assertIn("will not guess", result["answer"])

    def test_live_document_is_searchable_immediately(self):
        index = BM25Index()
        index.add(Document("D1", "Alpha", "cooling towers reject heat"))
        self.assertEqual(index.search("battery runtime"), [])
        index.add(Document("D2", "Beta", "battery runtime is 12 minutes"))
        hits = index.search("battery runtime")
        self.assertEqual(hits[0].doc_id, "D2")

    def test_replacing_document_updates_index(self):
        index = BM25Index()
        index.add(Document("D1", "Alpha", "diesel generator"))
        index.add(Document("D1", "Alpha", "solar array"))
        self.assertEqual(index.search("diesel"), [])
        self.assertEqual(index.search("solar")[0].doc_id, "D1")
        self.assertEqual(len(index), 1)


class TestAudit(unittest.TestCase):
    def test_chain_verifies_and_head_moves(self):
        log = AuditLog()
        first = log.append("a", {"x": 1})
        second = log.append("b", {"y": 2})
        self.assertEqual(second["prev_hash"], first["hash"])
        result = log.verify()
        self.assertTrue(result["chain_valid"])
        self.assertEqual(result["entries"], 2)

    def test_tampering_is_detected_and_located(self):
        log = AuditLog()
        log.append("a", {"x": 1})
        log.append("b", {"y": 2})
        log.append("c", {"z": 3})
        log._entries[1]["data"]["y"] = 999  # simulate a silent edit
        result = log.verify()
        self.assertFalse(result["chain_valid"])
        self.assertEqual(result["broken_at_seq"], 1)

    def test_deletion_is_detected(self):
        log = AuditLog()
        for i in range(3):
            log.append("e", {"i": i})
        del log._entries[1]
        self.assertFalse(log.verify()["chain_valid"])

    def test_persistence_round_trip(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "audit.jsonl"
            log = AuditLog(path)
            log.append("a", {"x": 1})
            log.append("b", {"y": 2})
            reloaded = AuditLog(path)
            self.assertEqual(len(reloaded), 2)
            self.assertTrue(reloaded.verify()["chain_valid"])
            self.assertEqual(reloaded.head_hash, log.head_hash)


if __name__ == "__main__":
    unittest.main()
