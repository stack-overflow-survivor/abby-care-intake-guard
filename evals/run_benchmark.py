from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evals"))

from baselines import variant_answer
from intake_guard.agent import IntakeAgent
from intake_guard.dataset import ERROR_TYPES


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return round(ordered[index], 3)


def score_variant(agent: IntakeAgent, variant: str) -> dict:
    planted_by_type: Counter = Counter()
    detected_by_type: Counter = Counter()
    clean_total = 0
    clean_flagged = 0
    routing_correct = 0
    evidence_total = 0
    evidence_supported = 0
    latencies: list[float] = []

    for packet in agent.dataset.packets:
        result = variant_answer(agent, packet, variant)
        latencies.append(result["latency_ms"])
        found_types = {flag["error_type"] for flag in result["flags"]}
        for error_type in packet.planted_errors:
            planted_by_type[error_type] += 1
            if error_type in found_types:
                detected_by_type[error_type] += 1
        if not packet.planted_errors:
            clean_total += 1
            if result["flags"]:
                clean_flagged += 1
        if result["queue"] == packet.expected_queue:
            routing_correct += 1
        for flag in result["flags"]:
            for item in flag["evidence"]:
                evidence_total += 1
                if item["value"] in item["span_text"] and item["span_end"] > item["span_start"]:
                    evidence_supported += 1

    planted_total = sum(planted_by_type.values())
    detected_total = sum(detected_by_type.values())
    return {
        "planted_error_recall": round(detected_total / max(planted_total, 1), 4),
        "detected": detected_total,
        "planted": planted_total,
        "recall_by_type": {
            error_type: round(
                detected_by_type[error_type] / max(planted_by_type[error_type], 1), 4
            )
            for error_type in ERROR_TYPES
        },
        "false_flag_rate_clean": round(clean_flagged / max(clean_total, 1), 4),
        "clean_packets": clean_total,
        "routing_accuracy": round(routing_correct / max(len(agent.dataset.packets), 1), 4),
        "citation_span_precision": round(evidence_supported / max(evidence_total, 1), 4),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_mean_ms": round(statistics.mean(latencies), 3) if latencies else 0.0,
    }


def main() -> None:
    agent = IntakeAgent()
    state_counts = Counter(packet.state for packet in agent.dataset.packets)
    error_counts = Counter(
        error for packet in agent.dataset.packets for error in packet.planted_errors
    )
    report = {
        "dataset": {
            "packets": len(agent.dataset.packets),
            "documents": len(agent.dataset.documents),
            "states": dict(sorted(state_counts.items())),
            "clean_packets": sum(1 for packet in agent.dataset.packets if not packet.planted_errors),
            "planted_errors": dict(sorted(error_counts.items())),
            "planted_error_total": sum(error_counts.values()),
        },
        "variants": {
            variant: score_variant(agent, variant)
            for variant in ["keyword_scan", "single_document_rules", "full_system"]
        },
    }
    output = ROOT / "evals" / "report.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
