#!/usr/bin/env python3
"""Convert extracted paragraphs into tagged semantic text-pool records."""

from __future__ import annotations

import argparse
import json
import logging
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger("text_pool_processor")
OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "output"


TOPIC_KEYWORDS = {
    "PCCC": {"pccc", "fire", "smoke", "extinguisher", "evacuation", "combustible"},
    "General Cleaning": {"cleaning", "clean", "sanitation", "dust", "dry tools"},
    "Electrical Maintenance": {"electrical", "power", "lockout", "shutdown", "voltage", "isolation"},
    "Visitor Access": {"visitor", "access", "escort", "reception", "host"},
    "Emergency Evacuation": {"evacuation", "emergency", "assembly", "alarm"},
    "Waste Handling": {"waste", "recyclable", "vendor", "disposal"},
    "Equipment Lockout": {"lockout", "tagout", "locked", "bypass"},
    "Incident Reporting": {"incident", "reporting", "observer", "evidence"},
    "Work Permit": {"permit", "approval", "reviewer", "signature"},
    "Shift Handover": {"handover", "shift", "incoming", "supervisor"},
}

ZONE_KEYWORDS = {
    "Tram_Dien_A": {"tram_dien_a", "transformer", "substation", "electrical room", "power shutdown"},
    "Chemical_Storage": {"chemical", "sds", "spill", "flammable"},
    "Warehouse_A": {"warehouse", "inventory", "vendor"},
    "Server_Room": {"server", "network", "data"},
}


@dataclass(frozen=True)
class TextPoolRecord:
    record_id: str
    source_file: str
    paragraph_index: int
    text: str
    topic: str
    scope: str
    zone_constraint: str | None
    keywords: list[str]


class TextPoolProcessor:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.records = records

    def process(self) -> list[TextPoolRecord]:
        pool: list[TextPoolRecord] = []
        for index, record in enumerate(self.records, start=1):
            text = self._normalize(record.get("text", ""))
            if not text:
                continue
            topic, matched = self._detect_topic(text)
            zone = self._detect_zone(text)
            scope = "restricted_zone" if zone else "general"
            pool.append(
                TextPoolRecord(
                    record_id=f"TP-{index:04d}",
                    source_file=str(record.get("source_file", "unknown")),
                    paragraph_index=int(record.get("paragraph_index", index)),
                    text=text,
                    topic=topic,
                    scope=scope,
                    zone_constraint=zone,
                    keywords=sorted(matched),
                )
            )
        return pool

    def _normalize(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _detect_topic(self, text: str) -> tuple[str, set[str]]:
        lowered = text.lower()
        best_topic = "Work Permit"
        best_matches: set[str] = set()
        for topic, keywords in TOPIC_KEYWORDS.items():
            matches = {word for word in keywords if word.lower() in lowered}
            if len(matches) > len(best_matches):
                best_topic = topic
                best_matches = matches
        return best_topic, best_matches

    def _detect_zone(self, text: str) -> str | None:
        lowered = text.lower()
        for zone, keywords in ZONE_KEYWORDS.items():
            normalized_zone = zone.lower()
            if normalized_zone in lowered or any(keyword in lowered for keyword in keywords):
                return zone
        return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Tag extracted paragraphs into a semantic text pool")
    parser.add_argument("--input", type=Path, default=OUTPUT_ROOT / "extracted_text.json")
    parser.add_argument("--output", type=Path, default=OUTPUT_ROOT / "text_pool.json")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    if not args.input.exists():
        LOGGER.error("Input extraction file not found: %s", args.input)
        return 1
    records = json.loads(args.input.read_text(encoding="utf-8"))
    pool = TextPoolProcessor(records).process()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps([asdict(item) for item in pool], indent=2, ensure_ascii=False), encoding="utf-8")
    LOGGER.info("Wrote %s text-pool records to %s", len(pool), args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
