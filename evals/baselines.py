from __future__ import annotations

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intake_guard.agent import IntakeAgent
from intake_guard.routing import risk_score, route_queue
from intake_guard.rules import RULE_CATALOG
from intake_guard.schemas import Flag, Packet

KEYWORD_RULES = [
    ("missing_signature", re.compile(r"Nurse signature: missing")),
    ("evv_gap", re.compile(r"location missing|EVV check out missing")),
    ("expired_certification", re.compile(r"certification expired", re.IGNORECASE)),
    ("overlapping_visits", re.compile(r"overlap", re.IGNORECASE)),
]


def keyword_scan_answer(packet: Packet) -> dict:
    """Flag packets by literal keyword matches in document text.

    This baseline mirrors a text search triage step. It cannot compare
    values across documents, so identity, diagnosis, hours, window, and
    stale version errors pass through.
    """
    started = time.perf_counter()
    flags: list[Flag] = []
    seen: set[str] = set()
    for document in packet.documents:
        for error_type, pattern in KEYWORD_RULES:
            if error_type in seen:
                continue
            match = pattern.search(document.text)
            if not match:
                continue
            seen.add(error_type)
            rule_id, severity, queue = RULE_CATALOG[error_type]
            flags.append(Flag(
                rule_id=rule_id,
                error_type=error_type,
                severity=severity,
                queue=queue,
                reason=f"Keyword match for {error_type} in {document.document_type}.",
                evidence=[{
                    "field": "keyword",
                    "value": match.group(0),
                    "source_id": document.source_id,
                    "document_type": document.document_type,
                    "page_number": document.page_number,
                    "span_start": match.start(),
                    "span_end": match.end(),
                    "span_text": document.text[match.start():match.end()],
                }],
            ))
    return {
        "packet_id": packet.packet_id,
        "queue": route_queue(flags),
        "risk_score": risk_score(flags),
        "flags": [flag.to_dict() for flag in flags],
        "latency_ms": (time.perf_counter() - started) * 1000,
    }


def variant_answer(agent: IntakeAgent, packet: Packet, variant: str) -> dict:
    if variant == "keyword_scan":
        return keyword_scan_answer(packet)
    if variant == "single_document_rules":
        return agent.review_packet(packet, mode="single_document")
    if variant == "full_system":
        return agent.review_packet(packet, mode="full")
    raise ValueError(f"Unknown variant: {variant}")
