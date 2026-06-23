#!/usr/bin/env python3
"""Validate generated outputs for count, size, and duplicate bytes."""

from __future__ import annotations

import argparse
import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path


LOGGER = logging.getLogger("validator")
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = REPO_ROOT / "output"


@dataclass(frozen=True)
class FileMetric:
    metric_id: str
    filename: str
    size_bytes: int
    md5: str
    duplicate_status: str
    size_status: str


class OutputValidator:
    def __init__(self, output_root: Path, max_mib: int) -> None:
        self.output_root = output_root
        self.max_bytes = max_mib * 1024 * 1024

    def scan(self) -> list[FileMetric]:
        files = [
            path
            for path in sorted(self.output_root.rglob("*"))
            if path.is_file() and path.name != "qa_report.md"
        ]
        hash_counts: dict[str, int] = {}
        raw: list[tuple[Path, int, str]] = []
        for path in files:
            digest = self._md5(path)
            size = path.stat().st_size
            raw.append((path, size, digest))
            hash_counts[digest] = hash_counts.get(digest, 0) + 1

        metrics: list[FileMetric] = []
        for index, (path, size, digest) in enumerate(raw, start=1):
            metrics.append(
                FileMetric(
                    metric_id=f"QA-{index:05d}",
                    filename=str(path.relative_to(self.output_root)).replace("\\", "/"),
                    size_bytes=size,
                    md5=digest,
                    duplicate_status="DUPLICATE" if hash_counts[digest] > 1 else "UNIQUE",
                    size_status="OK" if size < self.max_bytes else "TOO_LARGE",
                )
            )
        return metrics

    def validate(self, expected_min: int) -> tuple[bool, list[FileMetric], list[str]]:
        metrics = self.scan()
        errors: list[str] = []
        if len(metrics) < expected_min:
            errors.append(f"Expected at least {expected_min} files, found {len(metrics)}")
        duplicate_count = sum(1 for item in metrics if item.duplicate_status == "DUPLICATE")
        if duplicate_count:
            errors.append(f"Found {duplicate_count} duplicate files by MD5")
        large_count = sum(1 for item in metrics if item.size_status != "OK")
        if large_count:
            errors.append(f"Found {large_count} files at or above configured maximum size")
        return not errors, metrics, errors

    def write_report(self, metrics: list[FileMetric], errors: list[str], report_path: Path) -> None:
        unique_count = sum(1 for item in metrics if item.duplicate_status == "UNIQUE")
        lines = [
            "# QA Validation Report",
            "",
            f"- Files scanned: {len(metrics)}",
            f"- Unique files: {unique_count}",
            f"- Duplicate files: {len(metrics) - unique_count}",
            f"- Status: {'PASS' if not errors else 'FAIL'}",
            "",
        ]
        if errors:
            lines.append("## Errors")
            lines.extend(f"- {error}" for error in errors)
            lines.append("")
        lines.extend([
            "## Metrics",
            "",
            "| ID | Filename | Size (bytes) | MD5 | Duplication Status | Size Status |",
            "|---|---:|---:|---|---|---|",
        ])
        for item in metrics:
            lines.append(
                f"| {item.metric_id} | {item.filename} | {item.size_bytes} | "
                f"{item.md5} | {item.duplicate_status} | {item.size_status} |"
            )
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("\n".join(lines), encoding="utf-8")

    def _md5(self, path: Path) -> str:
        digest = hashlib.md5()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate generated output files")
    parser.add_argument("--output-root", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--report", type=Path, default=OUTPUT_ROOT / "qa_report.md")
    parser.add_argument("--expected-min", type=int, default=20)
    parser.add_argument("--max-mib", type=int, default=50)
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    validator = OutputValidator(args.output_root, args.max_mib)
    passed, metrics, errors = validator.validate(args.expected_min)
    validator.write_report(metrics, errors, args.report)
    for error in errors:
        LOGGER.error("%s", error)
    LOGGER.info("Wrote QA report to %s", args.report)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
