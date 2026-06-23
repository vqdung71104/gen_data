#!/usr/bin/env python3
"""Generate conflict-resolved document payloads from a strict assembly matrix."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import logging
import random
import shutil
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger("matrix_generator")
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = REPO_ROOT / "output"
CONFIG_PATH = REPO_ROOT / "step1_config_manager" / "master_config.json"
TEXT_POOL_PATH = OUTPUT_ROOT / "text_pool.json"


@dataclass(frozen=True)
class MatrixDocument:
    document_id: str
    title: str
    topic: str
    department: str
    floor: str
    zone: str
    revision: str
    sections: list[dict[str, str]]
    conflict_log: list[str]
    uniqueness_salt: str


class RuleEngine:
    """Applies restricted-zone constraints before content is assembled."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    def resolve(self, topic: str, department: str, zone: str, text_pool: list[dict[str, Any]]) -> tuple[list[dict[str, str]], list[str]]:
        conflict_log: list[str] = []
        restricted = self.config.get("restricted_zones", {}).get(zone)
        selected_text = self._select_pool_text(topic, zone, text_pool)

        if restricted:
            authorized = set(restricted.get("authorized_departments", []))
            overrides = restricted.get("override_paragraphs", {})
            if department not in authorized:
                conflict_log.append(
                    f"{zone}: department '{department}' is not authorized; access language restricted."
                )
            if topic in overrides:
                selected_text = overrides[topic]
                conflict_log.append(f"{zone}: topic '{topic}' replaced by restricted-zone override.")
            elif topic == "General Cleaning" and "PCCC" in restricted.get("pccc_rule", ""):
                selected_text = restricted["cleaning_rule"]
                conflict_log.append(f"{zone}: cleaning conflict resolved through cleaning_rule.")

        sections = [
            {"heading": "Purpose", "body": selected_text},
            {
                "heading": "Mandatory Controls",
                "body": self._controls(topic, department, zone, restricted),
            },
            {
                "heading": "Evidence and Records",
                "body": (
                    "The responsible supervisor must retain permits, attendance logs, photographs where relevant, "
                    "and reviewer signatures under the configured retention policy."
                ),
            },
        ]
        return sections, conflict_log

    def _select_pool_text(self, topic: str, zone: str, text_pool: list[dict[str, Any]]) -> str:
        exact_zone = [
            item["text"]
            for item in text_pool
            if item.get("topic") == topic and item.get("zone_constraint") == zone
        ]
        if exact_zone:
            return exact_zone[0]
        topic_matches = [item["text"] for item in text_pool if item.get("topic") == topic and not item.get("zone_constraint")]
        if topic_matches:
            return topic_matches[0]
        return (
            f"{topic} shall be performed according to approved work hours, documented permits, "
            "department supervision, and immediate escalation of unsafe conditions."
        )

    def _controls(self, topic: str, department: str, zone: str, restricted: dict[str, Any] | None) -> str:
        if restricted:
            permits = ", ".join(restricted.get("required_permits", []))
            return (
                f"{department} must confirm authorization for {zone}, obtain {permits}, "
                f"and apply the hard rule: {restricted.get('pccc_rule')}."
            )
        return (
            f"{department} owns first-line compliance for {topic} at {zone}. "
            "Any deviation requires supervisor approval before work continues."
        )


class MatrixGenerator:
    def __init__(self, config: dict[str, Any], text_pool: list[dict[str, Any]]) -> None:
        self.config = config
        self.text_pool = text_pool
        seed = int(config["generation"].get("random_seed", 0))
        self.random = random.Random(seed)
        self.rules = RuleEngine(config)

    def generate(self, count: int) -> list[MatrixDocument]:
        documents: list[MatrixDocument] = []
        matrix = itertools.product(
            self.config["topics"],
            self.config["departments"],
            self.config["floors"],
            self.config["zones"],
        )
        for index, (topic, department, floor, zone) in enumerate(matrix, start=1):
            if len(documents) >= count:
                break
            document_id = f"{self.config['formatting']['document_prefix']}-{index:04d}"
            sections, conflict_log = self.rules.resolve(topic, department, zone, self.text_pool)
            uniqueness_salt = self._salt(document_id, topic, department, floor, zone)
            documents.append(
                MatrixDocument(
                    document_id=document_id,
                    title=f"{topic} Procedure - {department} - {zone}",
                    topic=topic,
                    department=department,
                    floor=floor,
                    zone=zone,
                    revision=f"REV-{1 + index % 9}",
                    sections=sections,
                    conflict_log=conflict_log,
                    uniqueness_salt=uniqueness_salt,
                )
            )
        if len(documents) != count:
            raise RuntimeError(f"Unable to generate requested count {count}; produced {len(documents)}")
        return documents

    def _salt(self, *parts: str) -> str:
        digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
        return digest[:16]


class PayloadWriter:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir

    def write(self, documents: list[MatrixDocument]) -> None:
        if self.output_dir.exists():
            shutil.rmtree(self.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        for document in documents:
            path = self.output_dir / f"{document.document_id}.json"
            path.write_text(json.dumps(asdict(document), indent=2, ensure_ascii=False), encoding="utf-8")


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def load_text_pool() -> list[dict[str, Any]]:
    if not TEXT_POOL_PATH.exists():
        LOGGER.warning("%s not found; using empty text pool with generated fallback paragraphs", TEXT_POOL_PATH)
        return []
    return json.loads(TEXT_POOL_PATH.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate conflict-free regulatory payloads")
    parser.add_argument("--mode", choices=["sample", "full"], default="sample")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT / "matrix_payloads")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    try:
        config = load_config()
        count = int(config["generation"]["sample_count"] if args.mode == "sample" else config["generation"]["full_count"])
        documents = MatrixGenerator(config, load_text_pool()).generate(count)
        PayloadWriter(args.output_dir).write(documents)
    except Exception as exc:
        LOGGER.exception("Matrix generation failed: %s", exc)
        return 1
    LOGGER.info("Wrote %s matrix payloads to %s", len(documents), args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
