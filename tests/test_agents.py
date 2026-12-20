import unittest

from veritrace.orchestrator import VeriTrace

SUBMITTAL = {
    "submittal_id": "SUB-UPS-001", "equipment_tag": "UPS-A1",
    "vendor": "VendorCo", "received_on": "2026-12-20",
    "parameters": {"battery_runtime_min": 12, "thdi_pct": 8,
                   "efficiency_pct": 96.5,
                   "output_voltage_deviation_pct": 0.8},
}


class TestSpecGuard(unittest.TestCase):
    def setUp(self):
        self.app = VeriTrace()
        self.app.load_seed_data()

    def test_worked_example_major_fail_no_block(self):
        result = self.app.specguard.check(dict(SUBMITTAL))
        self.assertEqual(result["summary"]["total"], 4)
        self.assertEqual(result["summary"]["by_status"], {"pass": 3, "fail": 1})
        self.assertFalse(result["summary"]["block_dispatch"])
        thdi = [f for f in result["findings"] if f["spec_id"] == "SPEC-UPS-002"][0]
        self.assertEqual(thdi["status"], "fail")
        self.assertEqual(thdi["severity"], "major")
        self.assertEqual(thdi["citation"], "IEEE 519-2014")
        self.assertEqual(len(thdi["evidence_hash"]), 64)

    def test_critical_fail_blocks_dispatch(self):
        bad = {**SUBMITTAL, "parameters": {**SUBMITTAL["parameters"],
                                           "battery_runtime_min": 8,
                                           "thdi_pct": 4}}
        result = self.app.specguard.check(bad)
        self.assertEqual(result["summary"]["critical_failures"], 1)
        self.assertTrue(result["summary"]["block_dispatch"])

    def test_missing_parameter_is_flagged_not_passed(self):
        partial = {**SUBMITTAL, "parameters": {"thdi_pct": 4}}
        result = self.app.specguard.check(partial)
        statuses = {f["parameter"]: f["status"] for f in result["findings"]}
        self.assertEqual(statuses["battery_runtime_min"], "missing")
        self.assertTrue(result["summary"]["block_dispatch"])

    def test_missing_required_field_raises(self):
        with self.assertRaises(ValueError):
            self.app.specguard.check({"equipment_tag": "UPS-A1"})

    def test_every_finding_is_audited(self):
        before = len(self.app.audit)
        self.app.specguard.check(dict(SUBMITTAL))
        # 4 findings + 1 summary
        self.assertEqual(len(self.app.audit) - before, 5)
        self.assertTrue(self.app.verify_audit()["chain_valid"])


class TestOtherAgents(unittest.TestCase):
    def setUp(self):
        self.app = VeriTrace()
        self.app.load_seed_data()

    def test_schedule_sentry_ranks_critical_first(self):
        result = self.app.schedule_sentry.assess([
            {"name": "Safe task", "float_days": 30, "planned_pct": 50,
             "actual_pct": 50, "procurement": "delivered"},
            {"name": "Critical task", "float_days": 0, "planned_pct": 80,
             "actual_pct": 40, "procurement": "delayed"},
        ])
        self.assertEqual(result["activities"][0]["activity"], "Critical task")
        self.assertEqual(result["activities"][0]["risk_level"], "high")
        self.assertTrue(result["activities"][0]["reasons"])

    def test_supply_chain_impact_is_transitive(self):
        graph = {"Hall": ["UPS"], "UPS": ["Battery"], "Battery": ["CellPlant"],
                 "GEN": ["Engine"]}
        result = self.app.supply_chain_eye.impact(graph, "CellPlant")
        nodes = {a["node"] for a in result["affected"]}
        self.assertEqual(nodes, {"Battery", "UPS", "Hall"})
        hall = [a for a in result["affected"] if a["node"] == "Hall"][0]
        self.assertEqual(hall["path"], ["CellPlant", "Battery", "UPS", "Hall"])

    def test_commissioning_critical_first_and_halts(self):
        result = self.app.commissioning.sequence(self.app.specguard.specs, "UPS")
        self.assertEqual(result["steps"][0]["severity"], "critical")
        self.assertEqual(result["steps"][0]["on_fail"], "halt sequence")

    def test_orchestrator_routing_and_unknown_kind(self):
        out = self.app.route({"kind": "ask",
                              "payload": {"question": "THDi limit for UPS?"}})
        self.assertTrue(out["result"]["grounded"])
        with self.assertRaises(ValueError):
            self.app.route({"kind": "nonsense", "payload": {}})


if __name__ == "__main__":
    unittest.main()


class TestDocumentsApi(unittest.TestCase):
    def setUp(self):
        self.app = VeriTrace()
        self.app.load_seed_data()

    def test_add_document_is_live_and_audited(self):
        before = len(self.app.list_documents())
        added = self.app.add_document(
            "Chiller sequencing note", "Commissioning plan",
            "Chillers stage on at 70 percent load with lead-lag rotation weekly.")
        self.assertEqual(added["documents"], before + 1)
        result = self.app.brain.ask("When do chillers stage on?")
        self.assertTrue(result["grounded"])
        self.assertEqual(result["citations"][0]["doc_id"], added["doc_id"])
        self.assertTrue(self.app.verify_audit()["chain_valid"])

    def test_add_document_requires_title_and_text(self):
        with self.assertRaises(ValueError):
            self.app.add_document("", "src", "text")
        with self.assertRaises(ValueError):
            self.app.add_document("title", "src", "  ")

    def test_list_specs_covers_all_equipment(self):
        equipment = {s["equipment"] for s in self.app.list_specs()}
        self.assertEqual(equipment, {"UPS", "GEN", "CRAH", "PDU", "BAT"})


class TestClassifier(unittest.TestCase):
    def setUp(self):
        self.app = VeriTrace()
        self.app.load_seed_data()

    def test_classifies_disciplines(self):
        cases = {
            "UPS THDi distortion battery runtime": "ups-electrical",
            "generator diesel fuel autonomy tank": "generator",
            "chiller supply air temperature containment": "cooling",
            "PDU branch circuit loading breaker": "power-distribution",
            "critical path float procurement delay": "schedule-supply",
            "audit trail hash chain compliance evidence": "compliance-audit",
        }
        for text, expected in cases.items():
            self.assertEqual(self.app.classify(text)["category"], expected, text)

    def test_probabilities_sum_to_one(self):
        result = self.app.classify("UPS battery runtime efficiency")
        self.assertAlmostEqual(sum(result["probabilities"].values()), 1.0, places=2)

    def test_evaluation_is_measured(self):
        ev = self.app.classifier_evaluation()
        self.assertEqual(ev["examples"], 60)
        self.assertGreater(ev["accuracy"], 0.5)
