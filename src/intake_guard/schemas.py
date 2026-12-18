from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any


@dataclass
class Document:
    source_id: str
    packet_id: str
    document_type: str
    title: str
    text: str
    page_number: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Packet:
    packet_id: str
    state: str
    patient_name: str
    caregiver_name: str
    review_date: str
    documents: list[Document]
    planted_errors: list[str] = field(default_factory=list)
    expected_queue: str = "auto_clear"

    def to_dict(self, include_documents: bool = True) -> dict[str, Any]:
        data = {
            "packet_id": self.packet_id,
            "state": self.state,
            "patient_name": self.patient_name,
            "caregiver_name": self.caregiver_name,
            "review_date": self.review_date,
            "planted_errors": self.planted_errors,
            "expected_queue": self.expected_queue,
        }
        if include_documents:
            data["documents"] = [doc.to_dict() for doc in self.documents]
        return data


@dataclass
class ExtractedField:
    name: str
    value: str
    source_id: str
    document_type: str
    span_start: int
    span_end: int
    span_text: str
    page_number: int = 1

    def evidence(self) -> dict[str, Any]:
        return {
            "field": self.name,
            "value": self.value,
            "source_id": self.source_id,
            "document_type": self.document_type,
            "page_number": self.page_number,
            "span_start": self.span_start,
            "span_end": self.span_end,
            "span_text": self.span_text,
        }


@dataclass
class Visit:
    visit_id: str
    visit_date: str
    start_time: str
    end_time: str
    caregiver_id: str
    evv_check_in: str
    evv_check_out: str
    location_status: str
    source_id: str
    span_start: int
    span_end: int
    span_text: str

    def evidence(self, value: str) -> dict[str, Any]:
        return {
            "field": "visit",
            "value": value,
            "source_id": self.source_id,
            "document_type": "visit_log",
            "page_number": 1,
            "span_start": self.span_start,
            "span_end": self.span_end,
            "span_text": self.span_text,
        }


@dataclass
class Flag:
    rule_id: str
    error_type: str
    severity: str
    queue: str
    reason: str
    evidence: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def parse_time(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)
