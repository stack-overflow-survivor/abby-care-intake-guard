from __future__ import annotations

import time

from .checks import run_checks
from .dataset import Dataset, build_dataset
from .extract import ExtractedPacket
from .routing import risk_score, route_queue, verify_evidence
from .rules import get_rule_pack
from .schemas import Packet


class IntakeAgent:
    """Tool orchestrator for intake packet review.

    Tools run in a fixed order. Load packet, extract fields, load the
    state rule pack, run checks, score risk, route the exception, and
    verify evidence. Output routes work to humans and never makes a
    clinical or coverage decision.
    """

    def __init__(self, dataset: Dataset | None = None):
        self.dataset = dataset or build_dataset()
        self.packets = {packet.packet_id: packet for packet in self.dataset.packets}

    def review_packet(self, packet: Packet, mode: str = "full") -> dict:
        started = time.perf_counter()
        trace: list[str] = []

        trace.append("extract_fields")
        extracted = ExtractedPacket(packet)

        trace.append("load_rule_pack")
        pack = get_rule_pack(packet.state)

        trace.append("run_checks")
        flags = run_checks(extracted, pack, mode=mode)

        trace.append("score_risk")
        score = risk_score(flags)

        trace.append("route_exception")
        queue = route_queue(flags)

        trace.append("verify_evidence")
        verification = verify_evidence(flags)

        return {
            "packet_id": packet.packet_id,
            "state": packet.state,
            "rule_pack_version": f"{pack.state} {pack.version}",
            "review_date": packet.review_date,
            "queue": queue,
            "risk_score": score,
            "flag_count": len(flags),
            "flags": [flag.to_dict() for flag in flags],
            "extracted_field_count": len(extracted.fields),
            "visit_count": len(extracted.visits),
            "verification": verification,
            "tool_trace": trace,
            "latency_ms": round((time.perf_counter() - started) * 1000, 3),
            "decision_boundary": "Human review routing only. No clinical or coverage decision.",
        }

    def review_by_id(self, packet_id: str, mode: str = "full") -> dict:
        try:
            packet = self.packets[packet_id]
        except KeyError as error:
            raise ValueError(f"Unknown packet id: {packet_id}") from error
        return self.review_packet(packet, mode=mode)

    def queue_summary(self) -> dict[str, int]:
        summary: dict[str, int] = {}
        for packet in self.dataset.packets:
            queue = self.review_packet(packet)["queue"]
            summary[queue] = summary.get(queue, 0) + 1
        return summary
