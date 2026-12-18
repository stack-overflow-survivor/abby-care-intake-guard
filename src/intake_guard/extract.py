from __future__ import annotations

import re

from .schemas import Document, ExtractedField, Packet, Visit

FIELD_PATTERNS = {
    "patient_name": re.compile(r"Patient: ([A-Za-z]+ [A-Za-z]+)\."),
    "patient_id": re.compile(r"Patient ID: (P[0-9]+)\."),
    "caregiver_name": re.compile(r"Caregiver: ([A-Za-z]+ [A-Za-z]+)\."),
    "caregiver_id": re.compile(r"Caregiver ID: (C[0-9]+)[. ]"),
    "state": re.compile(r"State: ([A-Z]{2})\."),
    "diagnosis_code": re.compile(r"Diagnosis code: ([A-Z][0-9]{2}(?:\.[0-9]+)?)\."),
    "authorized_hours": re.compile(r"Authorized hours per week: ([0-9]+(?:\.[0-9]+)?)\."),
    "billed_hours": re.compile(r"Billed hours total: ([0-9]+(?:\.[0-9]+)?)\."),
    "certification_expires": re.compile(r"Certification expires: ([0-9]{4}-[0-9]{2}-[0-9]{2})\."),
    "rule_pack_version": re.compile(r"Rule pack version: ([A-Z]{2} [0-9]{4}\.[0-9]+)\."),
    "nurse_signature": re.compile(r"Nurse signature: ([^.]+)\."),
    "authorization_window": re.compile(
        r"Authorization window: ([0-9]{4}-[0-9]{2}-[0-9]{2} through [0-9]{4}-[0-9]{2}-[0-9]{2})\."
    ),
    "authorization_number": re.compile(r"Authorization number: (AUTH[0-9]+)\."),
    "service_code": re.compile(r"Service code: ([A-Z][0-9]{4})\."),
}

VISIT_PATTERN = re.compile(
    r"Visit (V[0-9]+) date ([0-9]{4}-[0-9]{2}-[0-9]{2}) start ([0-9]{2}:[0-9]{2}) "
    r"end ([0-9]{2}:[0-9]{2}) caregiver ID (C[0-9]+) EVV check in ([0-9]{2}:[0-9]{2}|missing) "
    r"EVV check out ([0-9]{2}:[0-9]{2}|missing) location (verified|missing)\."
)


def extract_fields(document: Document) -> list[ExtractedField]:
    """Extract labeled fields with exact source spans.

    Pattern extraction keeps the benchmark reproducible offline. A model
    adapter can sit behind this interface for scanned packets, but every
    field still needs a span before a check can cite it.
    """
    fields: list[ExtractedField] = []
    for name, pattern in FIELD_PATTERNS.items():
        match = pattern.search(document.text)
        if not match:
            continue
        fields.append(ExtractedField(
            name=name,
            value=match.group(1),
            source_id=document.source_id,
            document_type=document.document_type,
            span_start=match.start(),
            span_end=match.end(),
            span_text=document.text[match.start():match.end()],
            page_number=document.page_number,
        ))
    return fields


def extract_visits(document: Document) -> list[Visit]:
    visits: list[Visit] = []
    for match in VISIT_PATTERN.finditer(document.text):
        visits.append(Visit(
            visit_id=match.group(1),
            visit_date=match.group(2),
            start_time=match.group(3),
            end_time=match.group(4),
            caregiver_id=match.group(5),
            evv_check_in=match.group(6),
            evv_check_out=match.group(7),
            location_status=match.group(8),
            source_id=document.source_id,
            span_start=match.start(),
            span_end=match.end(),
            span_text=document.text[match.start():match.end()],
        ))
    return visits


class ExtractedPacket:
    """Field lookup by document type plus parsed visit rows."""

    def __init__(self, packet: Packet):
        self.packet = packet
        self.fields: list[ExtractedField] = []
        self.by_document: dict[str, dict[str, ExtractedField]] = {}
        self.visits: list[Visit] = []
        for document in packet.documents:
            extracted = extract_fields(document)
            self.fields.extend(extracted)
            self.by_document[document.document_type] = {item.name: item for item in extracted}
            if document.document_type == "visit_log":
                self.visits = extract_visits(document)

    def field(self, document_type: str, name: str) -> ExtractedField | None:
        return self.by_document.get(document_type, {}).get(name)
