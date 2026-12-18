from __future__ import annotations

import random
from dataclasses import dataclass

from .rules import RULE_PACKS
from .schemas import Document, Packet

STATES = ["CO", "PA", "NJ", "FL"]
ERROR_TYPES = [
    "expired_certification",
    "hours_over_authorization",
    "overlapping_visits",
    "outside_authorization_window",
    "identity_mismatch",
    "missing_signature",
    "diagnosis_mismatch",
    "evv_gap",
    "stale_rule_version",
]
EXPECTED_QUEUE = {
    "clean": "auto_clear",
    "expired_certification": "billing_hold",
    "hours_over_authorization": "billing_hold",
    "overlapping_visits": "billing_hold",
    "outside_authorization_window": "billing_hold",
    "identity_mismatch": "operations_review",
    "missing_signature": "operations_review",
    "diagnosis_mismatch": "nurse_review",
    "evv_gap": "operations_review",
    "stale_rule_version": "operations_review",
}

FIRST_NAMES = [
    "Amara", "Benito", "Clara", "Desmond", "Elena", "Farid", "Grace", "Hector",
    "Imani", "Jonas", "Kavita", "Luis", "Mara", "Nolan", "Odessa", "Priya",
    "Quentin", "Rosa", "Samir", "Tessa",
]
LAST_NAMES = [
    "Alvarez", "Brooks", "Chen", "Delgado", "Ellis", "Foster", "Garcia", "Hughes",
    "Iqbal", "Johnson", "Kaur", "Lopez", "Mensah", "Nguyen", "Owens", "Patel",
    "Quinn", "Rivera", "Sharma", "Turner",
]
DIAGNOSES = ["G80.9", "F84.0", "Q90.9", "G40.909", "M62.81", "F79"]


@dataclass
class Dataset:
    packets: list[Packet]

    @property
    def documents(self) -> list[Document]:
        return [doc for packet in self.packets for doc in packet.documents]


def _scenario_plan() -> list[str]:
    plan = ["clean"] * 28
    for error in ERROR_TYPES:
        plan.extend([error] * 8)
    return plan


def build_dataset(seed: int = 42) -> Dataset:
    """Build 100 deterministic synthetic intake packets across four states.

    Clean packets total 28. Each planted error type appears in 8 packets.
    Names, identifiers, diagnoses, and rule values are fictional fixtures
    for evaluation, not real patient data or real state policy.
    """
    rng = random.Random(seed)
    scenarios = _scenario_plan()
    rng.shuffle(scenarios)
    packets: list[Packet] = []

    for index, scenario in enumerate(scenarios):
        packet_id = f"packet_{index + 1:04d}"
        state = STATES[index % len(STATES)]
        pack = RULE_PACKS[state]
        patient = f"{FIRST_NAMES[index % 20]} {LAST_NAMES[(index * 3) % 20]}"
        caregiver = f"{FIRST_NAMES[(index + 7) % 20]} {LAST_NAMES[(index * 3) % 20]}"
        patient_id = f"P{1001 + index}"
        caregiver_id = f"C{2001 + index}"
        diagnosis = DIAGNOSES[index % len(DIAGNOSES)]
        other_diagnosis = DIAGNOSES[(index + 1) % len(DIAGNOSES)]
        authorized_hours = 20
        billed_hours = 24 if scenario == "hours_over_authorization" else 20
        cert_expiry = "2025-12-31" if scenario == "expired_certification" else "2027-06-30"
        rule_version = pack.prior_version if scenario == "stale_rule_version" else pack.version
        care_plan_patient = patient
        care_plan_patient_id = patient_id
        cert_caregiver_id = caregiver_id
        if scenario == "identity_mismatch":
            if index % 2 == 0:
                care_plan_patient = f"{FIRST_NAMES[(index + 1) % 20]} {LAST_NAMES[(index * 3) % 20]}"
                care_plan_patient_id = f"P{9001 + index}"
            else:
                cert_caregiver_id = f"C{9001 + index}"
        care_plan_diagnosis = other_diagnosis if scenario == "diagnosis_mismatch" else diagnosis
        signature = "missing" if scenario == "missing_signature" else "signed by Nurse Dana Whitfield"

        documents = [
            Document(
                source_id=f"{packet_id}_eligibility",
                packet_id=packet_id,
                document_type="eligibility_letter",
                title=f"{patient} Eligibility Letter",
                text=(
                    f"Patient: {patient}. Patient ID: {patient_id}. State: {state}. "
                    f"Medicaid ID: MCD{700001 + index}. Diagnosis code: {diagnosis}. "
                    f"Eligibility effective 2026-01-01 through 2026-12-31. "
                    f"Rule pack version: {state} {rule_version}. "
                    f"Family caregiver program enrollment confirmed for review."
                ),
            ),
            Document(
                source_id=f"{packet_id}_care_plan",
                packet_id=packet_id,
                document_type="care_plan",
                title=f"{patient} Care Plan",
                text=(
                    f"Patient: {care_plan_patient}. Patient ID: {care_plan_patient_id}. "
                    f"Diagnosis code: {care_plan_diagnosis}. "
                    f"Authorized hours per week: {authorized_hours}. "
                    f"Caregiver: {caregiver}. Caregiver ID: {caregiver_id}. "
                    f"Care tasks include mobility support, meal preparation, and medication reminders. "
                    f"Nurse signature: {signature}."
                ),
            ),
            Document(
                source_id=f"{packet_id}_certification",
                packet_id=packet_id,
                document_type="caregiver_certification",
                title=f"{caregiver} Caregiver Certification",
                text=(
                    f"Caregiver: {caregiver}. Caregiver ID: {cert_caregiver_id}. "
                    f"Certification type: family caregiver training. Training hours: 40. "
                    f"Certification expires: {cert_expiry}. State: {state}."
                ),
            ),
            Document(
                source_id=f"{packet_id}_prior_authorization",
                packet_id=packet_id,
                document_type="prior_authorization",
                title=f"{patient} Prior Authorization",
                text=(
                    f"Patient: {patient}. Patient ID: {patient_id}. "
                    f"Authorization number: AUTH{5001 + index}. Diagnosis code: {diagnosis}. "
                    f"Authorized hours per week: {authorized_hours}. "
                    f"Authorization window: 2026-03-01 through 2026-05-31. "
                    f"Service code: T1019. Approved by plan reviewer."
                ),
            ),
        ]

        visit_lines = []
        dates = ["2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05", "2026-03-06"]
        for visit_index, visit_date in enumerate(dates):
            end_time = "17:00" if scenario == "hours_over_authorization" and visit_index == 0 else "13:00"
            actual_date = "2026-02-25" if scenario == "outside_authorization_window" and visit_index == 0 else visit_date
            check_out = "missing" if scenario == "evv_gap" and visit_index == 2 else end_time
            location = "missing" if scenario == "evv_gap" and visit_index == 2 else "verified"
            visit_lines.append(
                f"Visit V{visit_index + 1} date {actual_date} start 09:00 end {end_time} "
                f"caregiver ID {caregiver_id} EVV check in 09:02 EVV check out {check_out} "
                f"location {location}."
            )
        if scenario == "overlapping_visits":
            visit_lines.append(
                f"Visit V6 date 2026-03-03 start 11:00 end 15:00 caregiver ID {caregiver_id} "
                f"EVV check in 11:01 EVV check out 15:00 location verified."
            )
        documents.append(Document(
            source_id=f"{packet_id}_visit_log",
            packet_id=packet_id,
            document_type="visit_log",
            title=f"{patient} Visit Log",
            text=(
                f"Patient: {patient}. Patient ID: {patient_id}. "
                f"Caregiver: {caregiver}. Caregiver ID: {caregiver_id}. "
                + " ".join(visit_lines)
                + f" Billed hours total: {billed_hours}. Service code: T1019."
            ),
        ))

        packets.append(Packet(
            packet_id=packet_id,
            state=state,
            patient_name=patient,
            caregiver_name=caregiver,
            review_date="2026-03-10",
            documents=documents,
            planted_errors=[] if scenario == "clean" else [scenario],
            expected_queue=EXPECTED_QUEUE[scenario],
        ))

    return Dataset(packets=packets)
