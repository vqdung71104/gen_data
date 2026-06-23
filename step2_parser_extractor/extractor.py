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
    MOCK_BINARY_EXTENSIONS = {".docx", ".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp"}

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
        if suffix == ".pdf":
            return self._extract_pdf(file_path)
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

    def _extract_pdf(self, file_path: Path) -> str:
        try:
            import pypdfium2 as pdfium
            import pytesseract

            pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
            tessdata = str(Path(__file__).resolve().parent.parent / "tessdata")

            pdf = pdfium.PdfDocument(str(file_path))
            pages_text = []
            for page in pdf:
                bitmap = page.render(scale=2.0)
                image = bitmap.to_pil()
                text = pytesseract.image_to_string(image, lang="vie", config=f"--tessdata-dir {tessdata}")
                if text.strip():
                    pages_text.append(text.strip())
            LOGGER.info("OCR %s: %d trang", file_path.name, len(pages_text))
            return "\n\n".join(pages_text)
        except Exception as exc:
            LOGGER.warning("PDF OCR thất bại cho %s: %s", file_path, exc)
            return self._mock_binary_text(file_path)

    def _mock_binary_text(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower().lstrip(".")
        return (
            f"Trích xuất mô phỏng từ {file_path.name} ({suffix}). Tài liệu neo xác nhận rằng các biện pháp kiểm soát PCCC, "
            "phê duyệt của bộ phận, và giám sát khu vực hạn chế phải được duy trì trong các tài liệu được tạo ra.\n\n"
            "Vệ sinh chung có thể tiến hành ở các khu vực thông thường sau khi giấy phép làm việc được ký, nhưng các khu vực hạn chế "
            "yêu cầu ủy quyền đặc biệt và các bước cách ly được lập thành văn bản."
        )

    def _mock_anchor_paragraphs(self) -> list[ExtractedParagraph]:
        sample_text = [
            "Chính sách nội bộ của VinSmartFuture được ban hành theo quy định của Bộ luật Lao động 2019 và các văn bản hướng dẫn thi hành, nhằm đảm bảo môi trường làm việc chuyên nghiệp và minh bạch cho toàn thể nhân viên.",
            "Bảng lương VinSmartFuture được xây dựng theo hệ số bậc lương gồm 4 bậc: B1 (12.000.000 VNĐ), B2 (18.000.000 VNĐ), B3 (28.000.000 VNĐ) và M1 (55.000.000 VNĐ), áp dụng thống nhất toàn công ty từ ngày 01/01/2026.",
            "Tiến độ dự án phải được lập kế hoạch chi tiết với các milestone rõ ràng, quản lý rủi ro định kỳ mỗi sprint, và báo cáo tiến độ gửi Ban Giám đốc vào thứ Sáu hàng tuần.",
            "Quyết định khen thưởng được ban hành căn cứ vào kết quả đánh giá KPI quý, đóng góp sáng kiến cải tiến, và tham gia tích cực các hoạt động xây dựng văn hóa doanh nghiệp VinSmartFuture.",
            "Quyết định xử phạt kỷ luật được áp dụng theo Điều 124-127 Bộ luật Lao động 2019, gồm các hình thức: khiển trách, cảnh cáo, tạm đình chỉ công việc, và sa thải trong trường hợp vi phạm nghiêm trọng.",
            "Đơn tiến cử nhân sự phải nêu rõ năng lực chuyên môn, kết quả công việc trong 12 tháng gần nhất, và cam kết của người tiến cử về tính trung thực và khách quan của thông tin đề xuất.",
            "Biên bản họp phải ghi đầy đủ thành phần tham dự, nội dung thảo luận, kết luận và phân công công việc, được ký xác nhận bởi chủ trì cuộc họp và thư ký trong vòng 24 giờ sau khi họp.",
            "Chính sách bảo mật thông tin yêu cầu toàn bộ nhân viên ký cam kết bảo mật khi gia nhập công ty, không chia sẻ tài liệu nội bộ ra ngoài, và báo cáo ngay khi phát hiện rủi ro an ninh thông tin.",
            "Quy trình tuyển dụng và tiến cử nhân sự tại VinSmartFuture đề cao tính minh bạch, công bằng và dựa trên năng lực; ứng viên được đánh giá qua phỏng vấn kỹ thuật, bài kiểm tra năng lực và phỏng vấn văn hóa.",
            "Phòng máy chủ (Phong_May_Chu) áp dụng chính sách truy cập nghiêm ngặt: chỉ nhân viên được cấp phép mới được vào, mọi hoạt động phải ghi log, và tất cả thiết bị cá nhân phải được kiểm tra trước khi mang vào."
        ]
        return [
            ExtractedParagraph("built_in_anchor.txt", "txt", index, text)
            for index, text in enumerate(sample_text, start=1)
        ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract text from anchor documents")
    parser.add_argument("--input", type=Path, default=OUTPUT_ROOT.parent / "md_output" / "md_output", help="Anchor file or directory")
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
