#!/usr/bin/env python3
"""Render matrix payloads into office, data, and text formats."""

from __future__ import annotations

import argparse
import csv
import html
import json
import logging
from pathlib import Path
from typing import Any, Iterable


LOGGER = logging.getLogger("formatter")
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = REPO_ROOT / "output"
CONFIG_PATH = REPO_ROOT / "step1_config_manager" / "master_config.json"


class DocumentFormatter:
    def __init__(self, config: dict[str, Any], payload_dir: Path, output_dir: Path) -> None:
        self.config = config
        self.payload_dir = payload_dir
        self.output_dir = output_dir

    def render_all(self, limit: int | None = None) -> int:
        payloads = self._load_payloads(limit)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        half = len(payloads) // 2
        count = 0
        for i, payload in enumerate(payloads):
            base = self.output_dir / payload["document_id"]
            try:
                if i < half:
                    self._write_pdf(base.with_suffix(".pdf"), payload)
                else:
                    self._write_md(base.with_suffix(".md"), payload)
                count += 1
            except PermissionError as exc:
                LOGGER.warning("Skipped %s (file locked): %s", base.name, exc)
        return count

    def _load_payloads(self, limit: int | None) -> list[dict[str, Any]]:
        files = sorted(self.payload_dir.glob("*.json"))
        if limit is not None:
            files = files[:limit]
        if not files:
            raise FileNotFoundError(f"No matrix payloads found in {self.payload_dir}")
        return [json.loads(path.read_text(encoding="utf-8")) for path in files]

    def _plain_lines(self, payload: dict[str, Any]) -> list[str]:
        lines = [
            self.config["formatting"]["header_text"],
            payload["title"],
            f"ID: {payload['document_id']} | Revision: {payload['revision']}",
            f"Department: {payload['department']} | Floor: {payload['floor']} | Zone: {payload['zone']}",
            "",
        ]
        for section in payload["sections"]:
            lines.extend([section["heading"], section["body"], ""])
        if payload.get("conflict_log"):
            lines.append("Conflict Resolution")
            lines.extend(payload["conflict_log"])
        lines.append(f"Uniqueness: {payload['uniqueness_salt']}")
        lines.append(self.config["formatting"]["footer_text"])
        return lines

    def _write_txt(self, path: Path, payload: dict[str, Any]) -> None:
        path.write_text("Format: TXT\n" + "\n".join(self._plain_lines(payload)), encoding="utf-8")

    def _write_md(self, path: Path, payload: dict[str, Any]) -> None:
        lines = [f"<!-- Format: MD -->", f"# {payload['title']}", ""]
        lines.append(f"**Document ID:** {payload['document_id']}  ")
        lines.append(f"**Department:** {payload['department']}  ")
        lines.append(f"**Floor:** {payload['floor']}  ")
        lines.append(f"**Zone:** {payload['zone']}")
        lines.append("")
        for section in payload["sections"]:
            lines.append(f"## {section['heading']}")
            lines.append(section["body"])
            lines.append("")
        if payload.get("conflict_log"):
            lines.append("## Conflict Resolution")
            lines.extend(f"- {entry}" for entry in payload["conflict_log"])
        path.write_text("\n".join(lines), encoding="utf-8")

    def _write_html(self, path: Path, payload: dict[str, Any]) -> None:
        section_html = "\n".join(
            f"<section><h2>{html.escape(section['heading'])}</h2><p>{html.escape(section['body'])}</p></section>"
            for section in payload["sections"]
        )
        conflicts = "".join(f"<li>{html.escape(item)}</li>" for item in payload.get("conflict_log", []))
        conflict_block = f"<h2>Conflict Resolution</h2><ul>{conflicts}</ul>" if conflicts else ""
        page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{html.escape(payload['title'])}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 40px; line-height: 1.5; }}
    header, footer {{ color: #445; border-bottom: 1px solid #ccd; padding-bottom: 8px; }}
    footer {{ border-bottom: 0; border-top: 1px solid #ccd; padding-top: 8px; margin-top: 32px; }}
    table {{ border-collapse: collapse; margin: 16px 0; }}
    td, th {{ border: 1px solid #ccd; padding: 6px 10px; }}
  </style>
</head>
<body>
  <header>{html.escape(self.config['formatting']['header_text'])} | Format: {html.escape(path.suffix.lstrip('.').upper())}</header>
  <h1>{html.escape(payload['title'])}</h1>
  <table>
    <tr><th>ID</th><td>{html.escape(payload['document_id'])}</td></tr>
    <tr><th>Department</th><td>{html.escape(payload['department'])}</td></tr>
    <tr><th>Floor</th><td>{html.escape(payload['floor'])}</td></tr>
    <tr><th>Zone</th><td>{html.escape(payload['zone'])}</td></tr>
  </table>
  {section_html}
  {conflict_block}
  <footer>{html.escape(self.config['formatting']['footer_text'])} | {html.escape(payload['uniqueness_salt'])}</footer>
</body>
</html>
"""
        path.write_text(page, encoding="utf-8")

    def _write_csv(self, path: Path, payload: dict[str, Any]) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["document_id", "title", "department", "floor", "zone", "section", "body"])
            for section in payload["sections"]:
                writer.writerow([
                    payload["document_id"],
                    payload["title"],
                    payload["department"],
                    payload["floor"],
                    payload["zone"],
                    section["heading"],
                    section["body"],
                ])

    def _write_xlsx(self, path: Path, payload: dict[str, Any]) -> None:
        try:
            from openpyxl import Workbook
        except ImportError:
            path.write_text("format,xlsx-fallback\n" + "\n".join(self._plain_lines(payload)), encoding="utf-8")
            return
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Regulatory Document"
        sheet.append(["Field", "Value"])
        for field in ("document_id", "title", "department", "floor", "zone", "revision"):
            sheet.append([field, payload[field]])
        sheet.append([])
        sheet.append(["Section", "Body"])
        for section in payload["sections"]:
            sheet.append([section["heading"], section["body"]])
        workbook.save(path)

    def _write_xls(self, path: Path, payload: dict[str, Any]) -> None:
        # HTML tables are readable by spreadsheet applications while avoiding legacy binary dependencies.
        metadata_rows = "".join(
            f"<tr><th>{html.escape(key)}</th><td>{html.escape(str(payload[key]))}</td></tr>"
            for key in ("document_id", "title", "department", "floor", "zone", "revision", "uniqueness_salt")
        )
        section_rows = "".join(
            f"<tr><td>{html.escape(section['heading'])}</td><td>{html.escape(section['body'])}</td></tr>"
            for section in payload["sections"]
        )
        path.write_text(
            f"<table><tr><th colspan=\"2\">Format: XLS</th></tr>{metadata_rows}"
            f"<tr><th>Section</th><th>Body</th></tr>{section_rows}</table>",
            encoding="utf-8",
        )

    def _write_docx(self, path: Path, payload: dict[str, Any]) -> None:
        try:
            from docx import Document
        except ImportError:
            path.write_text("Format: DOCX fallback\n" + "\n".join(self._plain_lines(payload)), encoding="utf-8")
            return
        doc = Document()
        doc.add_heading(payload["title"], 0)
        doc.add_paragraph(self.config["formatting"]["header_text"])
        table = doc.add_table(rows=0, cols=2)
        for key in ("document_id", "department", "floor", "zone", "revision"):
            cells = table.add_row().cells
            cells[0].text = key.replace("_", " ").title()
            cells[1].text = str(payload[key])
        for section in payload["sections"]:
            doc.add_heading(section["heading"], level=1)
            doc.add_paragraph(section["body"])
        doc.add_paragraph(self.config["formatting"]["footer_text"])
        doc.save(path)

    def _write_pptx(self, path: Path, payload: dict[str, Any]) -> None:
        try:
            from pptx import Presentation
        except ImportError:
            path.write_text("Format: PPTX fallback\n" + "\n\n".join(self._plain_lines(payload)), encoding="utf-8")
            return
        presentation = Presentation()
        title_slide = presentation.slides.add_slide(presentation.slide_layouts[0])
        title_slide.shapes.title.text = payload["title"]
        title_slide.placeholders[1].text = f"{payload['document_id']} | {payload['department']} | {payload['zone']}"
        for section in payload["sections"]:
            slide = presentation.slides.add_slide(presentation.slide_layouts[1])
            slide.shapes.title.text = section["heading"]
            slide.placeholders[1].text = section["body"]
        presentation.save(path)

    def _write_pdf(self, path: Path, payload: dict[str, Any]) -> None:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            path.write_text("Format: PDF fallback\n" + "\n".join(self._plain_lines(payload)), encoding="utf-8")
            return

        _FONTS_REGISTERED = getattr(self, "_fonts_registered", False)
        if not _FONTS_REGISTERED:
            pdfmetrics.registerFont(TTFont("Arial", r"C:\Windows\Fonts\arial.ttf"))
            pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
            self._fonts_registered = True

        header_img_path = self._make_header_image()
        pdf = canvas.Canvas(str(path), pagesize=A4)
        width, height = A4

        pdf.drawImage(header_img_path, 0, height - 80, width=width, height=80)

        pdf.setFont("Arial-Bold", 13)
        y = height - 100
        title = payload["title"]
        for chunk in self._wrap_lines([title], 85):
            pdf.drawString(40, y, chunk)
            y -= 18
        y -= 6

        pdf.setFont("Arial", 9)
        meta = (
            f"Phòng ban: {payload['department']}  |  Khu vực: {payload['zone']}  |  "
            f"Tầng: {payload['floor']}  |  Rev: {payload['revision']}"
        )
        pdf.drawString(40, y, meta[:120])
        y -= 20

        pdf.setStrokeColorRGB(0, 0.2, 0.4)
        pdf.line(40, y, width - 40, y)
        y -= 14

        pdf.setFont("Arial", 9)
        content_lines: list[str] = []
        for section in payload["sections"]:
            content_lines.append(section["heading"])
            content_lines.append("")
            content_lines.extend(section["body"].split("\n"))
            content_lines.append("")
        if payload.get("conflict_log"):
            content_lines.append("Ghi chú xử lý xung đột:")
            content_lines.extend(f"  - {e}" for e in payload["conflict_log"])
            content_lines.append("")

        for line in self._wrap_lines(content_lines, 100):
            if y < 50:
                pdf.drawString(40, 30, self.config["formatting"]["footer_text"])
                pdf.showPage()
                pdf.drawImage(header_img_path, 0, height - 80, width=width, height=80)
                y = height - 100
                pdf.setFont("Arial", 9)
            is_heading = line.startswith("CHƯƠNG")
            if is_heading:
                pdf.setFont("Arial-Bold", 10)
            pdf.drawString(40, y, line)
            if is_heading:
                pdf.setFont("Arial", 9)
            y -= 14

        pdf.drawString(40, 30, self.config["formatting"]["footer_text"])
        pdf.save()

    def _make_header_image(self) -> str:
        import os
        import tempfile
        cache = getattr(self, "_header_img_path", None)
        if cache and os.path.exists(cache):
            return cache
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp.close()
            self._header_img_path = tmp.name
            return tmp.name
        corp = self.config.get("corporation", {})
        img = Image.new("RGB", (842, 80), color=(0, 51, 102))
        draw = ImageDraw.Draw(img)
        draw.text((20, 12), corp.get("name", "VinSmartFuture"), fill=(255, 255, 255))
        draw.text((20, 46), corp.get("headquarters", ""), fill=(180, 210, 240))
        draw.text((620, 12), corp.get("short_name", "VSF"), fill=(255, 220, 0))
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        img.save(tmp.name)
        tmp.close()
        self._header_img_path = tmp.name
        return tmp.name

    def _wrap_lines(self, lines: Iterable[str], width: int) -> Iterable[str]:
        for line in lines:
            if not line:
                yield ""
                continue
            while len(line) > width:
                yield line[:width]
                line = line[width:]
            yield line


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render matrix payloads into 10 document/data formats")
    parser.add_argument("--mode", choices=["sample", "full"], default="sample")
    parser.add_argument("--payload-dir", type=Path, default=OUTPUT_ROOT / "matrix_payloads")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT / "formatted")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    config = load_config()
    limit = int(config["generation"]["sample_count"] if args.mode == "sample" else config["generation"]["full_count"])
    try:
        count = DocumentFormatter(config, args.payload_dir, args.output_dir).render_all(limit)
    except Exception as exc:
        LOGGER.exception("Formatting failed: %s", exc)
        return 1
    LOGGER.info("Rendered %s payloads into %s", count, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
