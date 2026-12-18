from __future__ import annotations

from datetime import timedelta

from .extract import ExtractedPacket
from .rules import RULE_CATALOG, RulePack
from .schemas import Flag, parse_date, parse_time

SINGLE_DOCUMENT_CHECKS = {
    "expired_certification",
    "overlapping_visits",
    "missing_signature",
    "evv_gap",
    "stale_rule_version",
}
CROSS_DOCUMENT_CHECKS = {
    "hours_over_authorization",
    "outside_authorization_window",
    "identity_mismatch",
    "diagnosis_mismatch",
}


def _flag(error_type: str, reason: str, evidence: list[dict]) -> Flag:
    rule_id, severity, queue = RULE_CATALOG[error_type]
    return Flag(
        rule_id=rule_id,
        error_type=error_type,
        severity=severity,
        queue=queue,
        reason=reason,
        evidence=evidence,
    )


def check_expired_certification(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    expiry = data.field("caregiver_certification", "certification_expires")
    if not expiry:
        return None
    deadline = parse_date(expiry.value) + timedelta(days=pack.certification_grace_days)
    if deadline < parse_date(data.packet.review_date):
        return _flag(
            "expired_certification",
            f"Caregiver certification expired on {expiry.value} before the review date "
            f"{data.packet.review_date}. Billing needs human review before submission.",
            [expiry.evidence()],
        )
    return None


def check_missing_signature(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    signature = data.field("care_plan", "nurse_signature")
    if pack.nurse_signature_required and signature and signature.value.strip() == "missing":
        return _flag(
            "missing_signature",
            "Care plan nurse signature is missing. Operations should request a signed copy.",
            [signature.evidence()],
        )
    return None


def check_stale_rule_version(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    version = data.field("eligibility_letter", "rule_pack_version")
    expected = f"{pack.state} {pack.version}"
    if version and version.value != expected:
        return _flag(
            "stale_rule_version",
            f"Packet cites rule pack {version.value} while the current pack is {expected}. "
            f"Operations should confirm which rules governed intake.",
            [version.evidence()],
        )
    return None


def check_evv_gap(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    for visit in data.visits:
        gaps = []
        if visit.evv_check_in == "missing":
            gaps.append("check in time")
        if visit.evv_check_out == "missing":
            gaps.append("check out time")
        if pack.evv_location_required and visit.location_status != "verified":
            gaps.append("verified location")
        if gaps:
            return _flag(
                "evv_gap",
                f"Visit {visit.visit_id} on {visit.visit_date} lacks "
                f"{' and '.join(gaps)} in electronic visit verification records.",
                [visit.evidence(visit.visit_id)],
            )
    return None


def check_overlapping_visits(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    visits = sorted(data.visits, key=lambda item: (item.visit_date, item.start_time))
    for first, second in zip(visits, visits[1:]):
        if first.visit_date != second.visit_date:
            continue
        if first.caregiver_id != second.caregiver_id:
            continue
        overlap = parse_time(first.end_time) - parse_time(second.start_time)
        if overlap > pack.overlap_tolerance_minutes:
            return _flag(
                "overlapping_visits",
                f"Visits {first.visit_id} and {second.visit_id} overlap by {overlap} minutes "
                f"for the same caregiver on {first.visit_date}. Billing should hold for review.",
                [first.evidence(first.visit_id), second.evidence(second.visit_id)],
            )
    return None


def check_hours_over_authorization(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    authorized = data.field("prior_authorization", "authorized_hours")
    billed = data.field("visit_log", "billed_hours")
    if authorized and billed and float(billed.value) > float(authorized.value):
        return _flag(
            "hours_over_authorization",
            f"Billed hours total {billed.value} exceeds authorized hours per week "
            f"{authorized.value}. Billing should hold the excess for review.",
            [authorized.evidence(), billed.evidence()],
        )
    return None


def check_outside_window(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    window = data.field("prior_authorization", "authorization_window")
    if not window:
        return None
    start_text, end_text = window.value.split(" through ")
    start, end = parse_date(start_text), parse_date(end_text)
    for visit in data.visits:
        visit_date = parse_date(visit.visit_date)
        if visit_date < start or visit_date > end:
            return _flag(
                "outside_authorization_window",
                f"Visit {visit.visit_id} on {visit.visit_date} falls outside the "
                f"authorization window {window.value}. Billing should hold for review.",
                [window.evidence(), visit.evidence(visit.visit_date)],
            )
    return None


def check_identity_mismatch(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    comparisons = [
        ("patient_id", "eligibility_letter", "care_plan"),
        ("patient_id", "eligibility_letter", "prior_authorization"),
        ("patient_id", "eligibility_letter", "visit_log"),
        ("caregiver_id", "care_plan", "caregiver_certification"),
        ("caregiver_id", "care_plan", "visit_log"),
    ]
    for field_name, left_doc, right_doc in comparisons:
        left = data.field(left_doc, field_name)
        right = data.field(right_doc, field_name)
        if left and right and left.value != right.value:
            label = "Patient" if field_name == "patient_id" else "Caregiver"
            return _flag(
                "identity_mismatch",
                f"{label} ID differs across documents. {left_doc} shows {left.value} "
                f"while {right_doc} shows {right.value}. Operations should confirm identity.",
                [left.evidence(), right.evidence()],
            )
    return None


def check_diagnosis_mismatch(data: ExtractedPacket, pack: RulePack) -> Flag | None:
    eligibility = data.field("eligibility_letter", "diagnosis_code")
    care_plan = data.field("care_plan", "diagnosis_code")
    authorization = data.field("prior_authorization", "diagnosis_code")
    values = {item.value for item in [eligibility, care_plan, authorization] if item}
    if len(values) > 1:
        evidence = [item.evidence() for item in [eligibility, care_plan, authorization] if item]
        return _flag(
            "diagnosis_mismatch",
            "Diagnosis code differs across eligibility, care plan, and prior authorization "
            "documents. A nurse should review the clinical record before billing.",
            evidence,
        )
    return None


CHECKS = {
    "expired_certification": check_expired_certification,
    "missing_signature": check_missing_signature,
    "stale_rule_version": check_stale_rule_version,
    "evv_gap": check_evv_gap,
    "overlapping_visits": check_overlapping_visits,
    "hours_over_authorization": check_hours_over_authorization,
    "outside_authorization_window": check_outside_window,
    "identity_mismatch": check_identity_mismatch,
    "diagnosis_mismatch": check_diagnosis_mismatch,
}


def run_checks(data: ExtractedPacket, pack: RulePack, mode: str = "full") -> list[Flag]:
    """Run checks by mode. Full mode adds cross document consistency.

    Flags route work to humans. No check approves care, denies care, or
    makes a clinical decision.
    """
    if mode == "single_document":
        names = SINGLE_DOCUMENT_CHECKS
    elif mode == "full":
        names = SINGLE_DOCUMENT_CHECKS | CROSS_DOCUMENT_CHECKS
    else:
        raise ValueError(f"Unknown check mode: {mode}")
    flags: list[Flag] = []
    for name in sorted(names):
        flag = CHECKS[name](data, pack)
        if flag:
            flags.append(flag)
    return flags
