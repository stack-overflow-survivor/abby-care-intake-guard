from __future__ import annotations

from .rules import QUEUE_PRIORITY, SEVERITY_WEIGHTS
from .schemas import Flag


def risk_score(flags: list[Flag]) -> int:
    return min(100, sum(SEVERITY_WEIGHTS[flag.severity] for flag in flags))


def route_queue(flags: list[Flag]) -> str:
    if not flags:
        return "auto_clear"
    return max((flag.queue for flag in flags), key=lambda queue: QUEUE_PRIORITY[queue])


def verify_evidence(flags: list[Flag]) -> dict:
    """Confirm every flag cites a span that contains its cited value."""
    checks = []
    for flag in flags:
        supported = bool(flag.evidence) and all(
            item["value"] in item["span_text"] and item["span_end"] > item["span_start"]
            for item in flag.evidence
        )
        checks.append({"rule_id": flag.rule_id, "supported": supported})
    return {
        "supported": all(item["supported"] for item in checks),
        "checks": checks,
    }
