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
    "Chính sách nội bộ": {"chính sách", "nội quy", "quy định", "điều lệ", "hướng dẫn", "quy trình", "ban hành", "nội quy lao động", "quy chế"},
    "Tiến độ dự án": {"tiến độ", "kế hoạch", "dự án", "deadline", "milestone", "sprint", "giai đoạn", "tiến trình", "kế hoạch dự án"},
    "Bảng lương": {"lương", "bậc lương", "hệ số", "phụ cấp", "thu nhập", "trả lương", "mức lương", "bảng lương", "lương cơ bản"},
    "Quyết định khen thưởng": {"khen thưởng", "tuyên dương", "thưởng", "danh hiệu", "chiến sĩ thi đua", "khen ngợi", "vinh danh"},
    "Quyết định xử phạt": {"xử phạt", "kỷ luật", "vi phạm", "cảnh cáo", "sa thải", "khiển trách", "tạm đình chỉ", "xử lý kỷ luật"},
    "Đơn tiến cử": {"tiến cử", "đề xuất", "giới thiệu", "ứng viên", "bổ nhiệm", "đề cử", "tiến cử nhân sự"},
    "Biên bản họp": {"biên bản", "họp", "hội nghị", "thảo luận", "nghị quyết", "kết luận họp", "biên bản cuộc họp"},
}

DEFAULT_TOPIC = "Chính sách nội bộ"

ZONE_KEYWORDS = {
    "Phong_May_Chu": {"phong_may_chu", "máy chủ", "server", "hạ tầng mạng", "data center", "phòng máy chủ", "network"},
    "Phong_RnD": {"nghiên cứu", "phát triển", "r&d", "phòng lab", "thí nghiệm", "prototype", "innovation"},
    "Van_Phong_Chinh": {"văn phòng", "lễ tân", "tiếp khách", "main office", "reception"},
    "Khu_Luu_Tru": {"lưu trữ", "kho", "tài liệu", "archive", "storage"},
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
        best_topic = DEFAULT_TOPIC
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
