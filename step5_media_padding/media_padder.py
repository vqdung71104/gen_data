#!/usr/bin/env python3
"""Render payload text to images and optionally append bounded zero-byte padding."""

from __future__ import annotations

import argparse
import json
import logging
import random
import shutil
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger("media_padder")
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = REPO_ROOT / "output"
CONFIG_PATH = REPO_ROOT / "step1_config_manager" / "master_config.json"


class MediaPaddingError(RuntimeError):
    """Raised when image rendering or padding fails."""


class MediaPadder:
    def __init__(self, config: dict[str, Any], payload_dir: Path, output_dir: Path) -> None:
        self.config = config
        self.payload_dir = payload_dir
        self.output_dir = output_dir
        self.random = random.Random(int(config["generation"].get("random_seed", 0)))

    def render_all(self, limit: int | None, padding: str, min_mib: int, max_mib: int) -> int:
        payloads = self._load_payloads(limit)
        if self.output_dir.exists():
            shutil.rmtree(self.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        for payload in payloads:
            for extension in self.config["formatting"]["media_extensions"]:
                path = self.output_dir / f"{payload['document_id']}.{extension}"
                self._render_image(path, payload, extension)
                if padding != "none":
                    self.pad_file(path, padding, min_mib, max_mib)
        return len(payloads)

    def _load_payloads(self, limit: int | None) -> list[dict[str, Any]]:
        files = sorted(self.payload_dir.glob("*.json"))
        if limit is not None:
            files = files[:limit]
        if not files:
            raise FileNotFoundError(f"No matrix payloads found in {self.payload_dir}")
        return [json.loads(path.read_text(encoding="utf-8")) for path in files]

    def _render_image(self, path: Path, payload: dict[str, Any], extension: str) -> None:
        try:
            from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
        except ImportError as exc:
            raise MediaPaddingError("Pillow is required for media rendering. Install step5 requirements.") from exc

        width, height = 1600, 1100
        image = Image.new("RGB", (width, height), color=(248, 250, 252))
        draw = ImageDraw.Draw(image)
        try:
            title_font = ImageFont.truetype("arial.ttf", 36)
            body_font = ImageFont.truetype("arial.ttf", 24)
        except OSError:
            title_font = ImageFont.load_default()
            body_font = ImageFont.load_default()

        draw.rectangle([(0, 0), (width, 120)], fill=(36, 72, 92))
        draw.text((42, 30), f"{payload['title']} [{extension.upper()}]", fill=(255, 255, 255), font=title_font)
        draw.text((42, 82), payload["document_id"], fill=(220, 238, 245), font=body_font)

        y = 160
        meta = [
            f"Department: {payload['department']}",
            f"Floor: {payload['floor']}",
            f"Zone: {payload['zone']}",
            f"Revision: {payload['revision']}",
        ]
        for line in meta:
            draw.text((52, y), line, fill=(20, 35, 45), font=body_font)
            y += 36
        y += 24
        for section in payload["sections"]:
            draw.text((52, y), section["heading"], fill=(20, 74, 88), font=body_font)
            y += 34
            for wrapped in self._wrap(section["body"], 96)[:5]:
                draw.text((76, y), wrapped, fill=(35, 43, 52), font=body_font)
                y += 30
            y += 20
            if y > height - 120:
                break
        draw.text((52, height - 60), f"Unique: {payload['uniqueness_salt']} | Format: {extension}", fill=(71, 85, 105), font=body_font)

        save_format = self._pillow_format(extension)
        save_kwargs: dict[str, Any] = {}
        if extension.lower() == "png":
            info = PngImagePlugin.PngInfo()
            info.add_text("document_id", payload["document_id"])
            info.add_text("format", extension)
            save_kwargs["pnginfo"] = info
        if save_format in {"JPEG", "WEBP"}:
            save_kwargs["quality"] = 90
        image.save(path, format=save_format, **save_kwargs)

    def pad_file(self, path: Path, padding: str, min_mib: int, max_mib: int) -> None:
        if padding == "production":
            target_bytes = self.random.randint(5, 48) * 1024 * 1024
        else:
            lower = max(1, min_mib)
            upper = min(48, max(max_mib, lower))
            target_bytes = self.random.randint(lower, upper) * 1024 * 1024

        max_bytes = int(self.config["generation"]["max_file_size_mib"]) * 1024 * 1024
        if target_bytes >= max_bytes:
            target_bytes = max_bytes - 1024

        current_size = path.stat().st_size
        if current_size >= target_bytes:
            LOGGER.debug("%s already exceeds target padding size", path.name)
            return
        remaining = target_bytes - current_size
        block = b"\x00" * min(1024 * 1024, remaining)
        with path.open("ab") as handle:
            while remaining > 0:
                write_size = min(len(block), remaining)
                handle.write(block[:write_size])
                remaining -= write_size

    def _pillow_format(self, extension: str) -> str:
        normalized = extension.lower()
        if normalized in {"jpg", "jpeg"}:
            return "JPEG"
        if normalized in {"tif", "tiff"}:
            return "TIFF"
        return normalized.upper()

    def _wrap(self, text: str, width: int) -> list[str]:
        words = text.split()
        lines: list[str] = []
        current: list[str] = []
        for word in words:
            if sum(len(item) + 1 for item in current) + len(word) > width:
                lines.append(" ".join(current))
                current = [word]
            else:
                current.append(word)
        if current:
            lines.append(" ".join(current))
        return lines


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render payload text to images and optionally pad files")
    parser.add_argument("--mode", choices=["sample", "full"], default="sample")
    parser.add_argument("--payload-dir", type=Path, default=OUTPUT_ROOT / "matrix_payloads")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT / "media")
    parser.add_argument("--padding", choices=["none", "bounded", "production"], default="none")
    parser.add_argument("--min-mib", type=int, default=1, help="Minimum MiB for bounded padding")
    parser.add_argument("--max-mib", type=int, default=2, help="Maximum MiB for bounded padding")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    config = load_config()
    limit = int(config["generation"]["sample_count"] if args.mode == "sample" else config["generation"]["full_count"])
    try:
        count = MediaPadder(config, args.payload_dir, args.output_dir).render_all(
            limit=limit,
            padding=args.padding,
            min_mib=args.min_mib,
            max_mib=args.max_mib,
        )
    except Exception as exc:
        LOGGER.exception("Media rendering failed: %s", exc)
        return 1
    LOGGER.info("Rendered %s payloads into media files at %s", count, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
