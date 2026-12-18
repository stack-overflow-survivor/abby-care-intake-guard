import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intake_guard.dataset import ERROR_TYPES, build_dataset
from intake_guard.extract import ExtractedPacket, extract_fields
from intake_guard.schemas import Document


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.dataset = build_dataset()

    def test_packet_and_document_counts(self):
        self.assertEqual(len(self.dataset.packets), 100)
        self.assertEqual(len(self.dataset.documents), 500)

    def test_four_states_present(self):
        counts = Counter(packet.state for packet in self.dataset.packets)
        self.assertEqual(set(counts), {"CO", "PA", "NJ", "FL"})
        self.assertTrue(all(count == 25 for count in counts.values()))

    def test_clean_and_error_distribution(self):
        clean = [packet for packet in self.dataset.packets if not packet.planted_errors]
        self.assertEqual(len(clean), 28)
        counts = Counter(
            error for packet in self.dataset.packets for error in packet.planted_errors
        )
        for error_type in ERROR_TYPES:
            self.assertEqual(counts[error_type], 8)

    def test_five_document_types_per_packet(self):
        for packet in self.dataset.packets:
            types = {doc.document_type for doc in packet.documents}
            self.assertEqual(types, {
                "eligibility_letter", "care_plan", "caregiver_certification",
                "prior_authorization", "visit_log",
            })


class ExtractTests(unittest.TestCase):
    def setUp(self):
        self.dataset = build_dataset()

    def test_every_field_span_contains_value(self):
        for packet in self.dataset.packets:
            extracted = ExtractedPacket(packet)
            self.assertTrue(extracted.fields)
            for item in extracted.fields:
                self.assertIn(item.value, item.span_text)
                self.assertGreater(item.span_end, item.span_start)

    def test_fractional_hours_keep_their_decimal_part(self):
        document = Document(
            source_id="doc_hours", packet_id="packet_x",
            document_type="prior_authorization", title="Hours",
            text="Authorized hours per week: 19.25. Billed hours total: 20.5.",
        )
        values = {item.name: item.value for item in extract_fields(document)}
        self.assertEqual(values["authorized_hours"], "19.25")
        self.assertEqual(values["billed_hours"], "20.5")

    def test_visit_rows_parse_with_evv_fields(self):
        for packet in self.dataset.packets:
            extracted = ExtractedPacket(packet)
            self.assertGreaterEqual(len(extracted.visits), 5)
            for visit in extracted.visits:
                self.assertIn(visit.visit_id, visit.span_text)
                self.assertIn(visit.location_status, {"verified", "missing"})


if __name__ == "__main__":
    unittest.main()
