import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intake_guard.agent import IntakeAgent
from intake_guard.dataset import ERROR_TYPES
from intake_guard.routing import risk_score, route_queue
from intake_guard.schemas import Flag


def packet_with(agent, error_type):
    return next(
        packet for packet in agent.dataset.packets
        if packet.planted_errors == [error_type]
    )


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.agent = IntakeAgent()

    def test_each_planted_error_type_is_detected(self):
        for error_type in ERROR_TYPES:
            with self.subTest(error_type=error_type):
                packet = packet_with(self.agent, error_type)
                result = self.agent.review_packet(packet)
                found = {flag["error_type"] for flag in result["flags"]}
                self.assertIn(error_type, found)
                self.assertEqual(result["queue"], packet.expected_queue)

    def test_clean_packets_auto_clear(self):
        for packet in self.agent.dataset.packets:
            if packet.planted_errors:
                continue
            result = self.agent.review_packet(packet)
            self.assertEqual(result["flags"], [])
            self.assertEqual(result["queue"], "auto_clear")
            self.assertEqual(result["risk_score"], 0)

    def test_every_flag_carries_rule_evidence_and_reason(self):
        for packet in self.agent.dataset.packets:
            result = self.agent.review_packet(packet)
            for flag in result["flags"]:
                self.assertTrue(flag["rule_id"].startswith("IG"))
                self.assertTrue(flag["reason"])
                self.assertTrue(flag["evidence"])
                for item in flag["evidence"]:
                    self.assertIn(item["value"], item["span_text"])

    def test_single_document_mode_misses_cross_document_errors(self):
        for error_type in [
            "hours_over_authorization", "outside_authorization_window",
            "identity_mismatch", "diagnosis_mismatch",
        ]:
            packet = packet_with(self.agent, error_type)
            result = self.agent.review_packet(packet, mode="single_document")
            found = {flag["error_type"] for flag in result["flags"]}
            self.assertNotIn(error_type, found)

    def test_diagnosis_mismatch_routes_to_nurse_review(self):
        packet = packet_with(self.agent, "diagnosis_mismatch")
        result = self.agent.review_packet(packet)
        self.assertEqual(result["queue"], "nurse_review")

    def test_billing_errors_route_to_billing_hold(self):
        for error_type in [
            "expired_certification", "hours_over_authorization",
            "overlapping_visits", "outside_authorization_window",
        ]:
            packet = packet_with(self.agent, error_type)
            self.assertEqual(self.agent.review_packet(packet)["queue"], "billing_hold")


class RoutingTests(unittest.TestCase):
    def test_queue_priority_and_risk_cap(self):
        flags = [
            Flag("IG009", "stale_rule_version", "low", "operations_review", "reason", []),
            Flag("IG007", "diagnosis_mismatch", "medium", "nurse_review", "reason", []),
            Flag("IG002", "hours_over_authorization", "high", "billing_hold", "reason", []),
        ]
        self.assertEqual(route_queue(flags), "billing_hold")
        self.assertEqual(risk_score(flags), 80)
        self.assertEqual(route_queue([]), "auto_clear")


if __name__ == "__main__":
    unittest.main()
