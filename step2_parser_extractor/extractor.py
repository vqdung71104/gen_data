#!/usr/bin/env python3
"""Extract text from local anchor documents without external services."""

from __future__ import annotations

import argparse
import json
import logging
import re
from dataclasses import dataclass, asdict
from html.parser import HTMLParser
from pathlib import Path


LOGGER = logging.getLogger("extractor")
OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "output"


class TextOnlyHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if cleaned:
            self.parts.append(cleaned)

    def text(self) -> str:
        return "\n".join(self.parts)


@dataclass(frozen=True)
class ExtractedParagraph:
    source_file: str
    source_type: str
    paragraph_index: int
    text: str


class AnchorExtractor:
    """Reads supported anchor files and returns normalized paragraphs."""

    TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json"}
    HTML_EXTENSIONS = {".html", ".htm"}
    MOCK_BINARY_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp"}

    def __init__(self, input_path: Path) -> None:
        self.input_path = input_path

    def extract(self) -> list[ExtractedParagraph]:
        files = self._discover_files()
        if not files:
            LOGGER.warning("No anchor files found at %s; using built-in sample anchors", self.input_path)
            return self._mock_anchor_paragraphs()

        paragraphs: list[ExtractedParagraph] = []
        for file_path in files:
            try:
                text = self._read_file(file_path)
            except OSError as exc:
                LOGGER.error("Failed to read %s: %s", file_path, exc)
                continue
            paragraphs.extend(self._split(file_path.name, file_path.suffix.lower(), text))
        return paragraphs

    def _discover_files(self) -> list[Path]:
        if self.input_path.is_file():
            return [self.input_path]
        if not self.input_path.exists():
            return []
        return [path for path in sorted(self.input_path.rglob("*")) if path.is_file()]

    def _read_file(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower()
        if suffix in self.TEXT_EXTENSIONS:
            return file_path.read_text(encoding="utf-8", errors="ignore")
        if suffix in self.HTML_EXTENSIONS:
            parser = TextOnlyHTMLParser()
            parser.feed(file_path.read_text(encoding="utf-8", errors="ignore"))
            return parser.text()
        if suffix in self.MOCK_BINARY_EXTENSIONS:
            return self._mock_binary_text(file_path)
        LOGGER.warning("Unsupported extension %s; treating as text", suffix)
        return file_path.read_text(encoding="utf-8", errors="ignore")

    def _split(self, source_file: str, source_type: str, text: str) -> list[ExtractedParagraph]:
        chunks = [part.strip() for part in re.split(r"\n\s*\n|(?<=[.!?])\s{2,}", text) if part.strip()]
        return [
            ExtractedParagraph(
                source_file=source_file,
                source_type=source_type.lstrip(".") or "unknown",
                paragraph_index=index,
                text=chunk,
            )
            for index, chunk in enumerate(chunks, start=1)
            if len(chunk) >= 20
        ]

    def _mock_binary_text(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower().lstrip(".")
        return (
            f"Mock extraction from {file_path.name} ({suffix}). The anchor states that PCCC access controls, "
            "department approval, and restricted-zone supervision must be preserved in generated documents.\n\n"
            "General Cleaning may proceed in ordinary areas after work permits are signed, but restricted areas "
            "require special authorization and documented isolation steps."
        )

    def _mock_anchor_paragraphs(self) -> list[ExtractedParagraph]:
        sample_text = [
            "PCCC policy requires clear evacuation routes, working extinguishers, posted emergency contacts, and immediate reporting of smoke or ignition risk.",
            "General Cleaning for office and production areas may be performed during approved work hours using non-flammable materials and signed shift checklists.",
            "Electrical Maintenance requires lockout, supervisor approval, calibrated tools, and a documented power restoration checklist.",
            "For Tram_Dien_A, PCCC enforcement is elevated: strictly no unauthorized entry, no stored combustibles, and access must be recorded by Security.",
            "For Tram_Dien_A, General Cleaning is prohibited unless power shutdown is confirmed and named Electrical personnel perform the work on Day 1.",
            "Visitor Access must be approved by Security, logged at reception, and matched to a responsible host department.",
            "Waste Handling must separate ordinary waste, recyclable packaging, and controlled materials before transfer to the external vendor.",
            "Incident Reporting requires the first observer to notify Security, preserve evidence, and submit a compliance report before the end of shift.",
            "Work Permit records must include the job owner, hazard controls, required permits, start time, end time, and reviewer signatures.",
            "Shift Handover must document open risks, locked equipment, temporary bypasses, and pending approvals for the incoming supervisor."
        ]
        return [
            ExtractedParagraph("built_in_anchor.txt", "txt", index, text)
            for index, text in enumerate(sample_text, start=1)
        ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract text from anchor documents")
    parser.add_argument("--input", type=Path, default=Path("anchors"), help="Anchor file or directory")
    parser.add_argument("--output", type=Path, default=OUTPUT_ROOT / "extracted_text.json")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    paragraphs = AnchorExtractor(args.input).extract()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps([asdict(item) for item in paragraphs], indent=2, ensure_ascii=False), encoding="utf-8")
    LOGGER.info("Wrote %s extracted paragraphs to %s", len(paragraphs), args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
