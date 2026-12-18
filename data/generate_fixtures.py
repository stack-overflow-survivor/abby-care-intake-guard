from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intake_guard.dataset import build_dataset
from intake_guard.extract import ExtractedPacket
from intake_guard.rules import RULE_PACKS


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def main() -> None:
    dataset = build_dataset()
    fixtures = ROOT / "data" / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    write_jsonl(fixtures / "packets.jsonl", [
        packet.to_dict(include_documents=False) for packet in dataset.packets
    ])
    write_jsonl(fixtures / "documents.jsonl", [
        doc.to_dict() for doc in dataset.documents
    ])
    ground_truth = []
    for packet in dataset.packets:
        extracted = ExtractedPacket(packet)
        ground_truth.append({
            "packet_id": packet.packet_id,
            "state": packet.state,
            "planted_errors": packet.planted_errors,
            "expected_queue": packet.expected_queue,
            "extracted_fields": [item.evidence() for item in extracted.fields],
            "visit_count": len(extracted.visits),
        })
    write_jsonl(fixtures / "ground_truth.jsonl", ground_truth)
    write_jsonl(fixtures / "rule_packs.jsonl", [
        {
            "state": pack.state,
            "version": pack.version,
            "prior_version": pack.prior_version,
            "effective_date": pack.effective_date,
            "certification_grace_days": pack.certification_grace_days,
            "overlap_tolerance_minutes": pack.overlap_tolerance_minutes,
            "evv_location_required": pack.evv_location_required,
            "nurse_signature_required": pack.nurse_signature_required,
            "max_daily_hours": pack.max_daily_hours,
        }
        for pack in RULE_PACKS.values()
    ])
    print(f"Wrote {len(dataset.packets)} packets and {len(dataset.documents)} documents.")


if __name__ == "__main__":
    main()
