from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RulePack:
    state: str
    version: str
    prior_version: str
    effective_date: str
    certification_grace_days: int
    overlap_tolerance_minutes: int
    evv_location_required: bool
    nurse_signature_required: bool
    max_daily_hours: float


# Synthetic rule packs. Values illustrate versioned state configuration.
# They are not a statement of real Medicaid policy in any state.
RULE_PACKS = {
    "CO": RulePack("CO", "2026.1", "2025.2", "2026-01-01", 0, 0, True, True, 12.0),
    "PA": RulePack("PA", "2026.2", "2025.4", "2026-01-01", 30, 15, True, True, 12.0),
    "NJ": RulePack("NJ", "2026.1", "2025.3", "2026-01-01", 0, 0, True, True, 10.0),
    "FL": RulePack("FL", "2026.3", "2025.1", "2026-01-01", 14, 10, True, True, 12.0),
}

SEVERITY_WEIGHTS = {"low": 10, "medium": 25, "high": 45, "critical": 70}

QUEUE_PRIORITY = {
    "auto_clear": 0,
    "operations_review": 1,
    "nurse_review": 2,
    "billing_hold": 3,
}

RULE_CATALOG = {
    "expired_certification": ("IG001", "high", "billing_hold"),
    "hours_over_authorization": ("IG002", "high", "billing_hold"),
    "overlapping_visits": ("IG003", "high", "billing_hold"),
    "outside_authorization_window": ("IG004", "high", "billing_hold"),
    "identity_mismatch": ("IG005", "high", "operations_review"),
    "missing_signature": ("IG006", "medium", "operations_review"),
    "diagnosis_mismatch": ("IG007", "medium", "nurse_review"),
    "evv_gap": ("IG008", "medium", "operations_review"),
    "stale_rule_version": ("IG009", "low", "operations_review"),
}


def get_rule_pack(state: str) -> RulePack:
    try:
        return RULE_PACKS[state]
    except KeyError as error:
        raise ValueError(f"No rule pack for state {state}") from error
