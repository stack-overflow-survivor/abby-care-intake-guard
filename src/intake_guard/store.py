from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .schemas import Packet


class IntakeStore:
    """SQLite store for packets, documents, and review flags."""

    def __init__(self, path: str | Path = ":memory:"):
        self.connection = sqlite3.connect(str(path))
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS packets (packet_id TEXT PRIMARY KEY, payload TEXT)"
        )
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS documents (source_id TEXT PRIMARY KEY, payload TEXT)"
        )
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS reviews (packet_id TEXT PRIMARY KEY, payload TEXT)"
        )

    def save_packets(self, packets: list[Packet]) -> None:
        self.connection.executemany(
            "INSERT OR REPLACE INTO packets VALUES (?, ?)",
            [(packet.packet_id, json.dumps(packet.to_dict(include_documents=False)))
             for packet in packets],
        )
        self.connection.executemany(
            "INSERT OR REPLACE INTO documents VALUES (?, ?)",
            [(doc.source_id, json.dumps(doc.to_dict()))
             for packet in packets for doc in packet.documents],
        )
        self.connection.commit()

    def save_review(self, review: dict) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO reviews VALUES (?, ?)",
            (review["packet_id"], json.dumps(review)),
        )
        self.connection.commit()

    def counts(self) -> dict[str, int]:
        return {
            table: self.connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ["packets", "documents", "reviews"]
        }
