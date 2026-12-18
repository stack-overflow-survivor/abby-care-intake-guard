import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intake_guard.agent import IntakeAgent
from intake_guard.rules import RULE_PACKS, get_rule_pack
from intake_guard.store import IntakeStore


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = IntakeAgent()

    def test_review_has_tool_trace_and_decision_boundary(self):
        result = self.agent.review_by_id("packet_0001")
        self.assertEqual(result["tool_trace"], [
            "extract_fields", "load_rule_pack", "run_checks",
            "score_risk", "route_exception", "verify_evidence",
        ])
        self.assertIn("No clinical or coverage decision", result["decision_boundary"])
        self.assertTrue(result["verification"]["supported"])

    def test_unknown_packet_raises(self):
        with self.assertRaises(ValueError):
            self.agent.review_by_id("packet_9999")

    def test_queue_summary_covers_all_packets(self):
        summary = self.agent.queue_summary()
        self.assertEqual(sum(summary.values()), 100)
        self.assertEqual(summary["auto_clear"], 28)

    def test_rule_packs_are_versioned_by_state(self):
        self.assertEqual(set(RULE_PACKS), {"CO", "PA", "NJ", "FL"})
        for pack in RULE_PACKS.values():
            self.assertNotEqual(pack.version, pack.prior_version)
        with self.assertRaises(ValueError):
            get_rule_pack("ZZ")


class StoreTests(unittest.TestCase):
    def test_store_counts(self):
        agent = IntakeAgent()
        store = IntakeStore()
        store.save_packets(agent.dataset.packets)
        store.save_review(agent.review_by_id("packet_0001"))
        counts = store.counts()
        self.assertEqual(counts["packets"], 100)
        self.assertEqual(counts["documents"], 500)
        self.assertEqual(counts["reviews"], 1)


if __name__ == "__main__":
    unittest.main()
