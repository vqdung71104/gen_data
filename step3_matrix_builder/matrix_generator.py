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

    def resolve(self, topic: str, department: str, zone: str, text_pool: list[dict[str, Any]], document_id: str = "") -> tuple[list[dict[str, str]], list[str]]:
        conflict_log: list[str] = []
        restricted = self.config.get("restricted_zones", {}).get(zone)
        selected_text = self._select_pool_text(topic, zone, text_pool, document_id)

        if restricted:
            authorized = set(restricted.get("authorized_departments", []))
            overrides = restricted.get("override_paragraphs", {})
            if department not in authorized:
                conflict_log.append(
                    f"{zone}: bộ phận '{department}' không có thẩm quyền; nội dung truy cập bị hạn chế."
                )
            if topic in overrides:
                selected_text = overrides[topic]
                conflict_log.append(f"{zone}: chủ đề '{topic}' được thay thế bởi nội dung ghi đè khu vực hạn chế.")
            elif topic == "An toàn vệ sinh lao động" and "PCCC" in restricted.get("pccc_rule", ""):
                selected_text = restricted["cleaning_rule"]
                conflict_log.append(f"{zone}: xung đột vệ sinh được giải quyết thông qua cleaning_rule.")

        company_name = self.config.get("corporation", {}).get("name", "VinSmartFuture")
        sections = [
            {
                "heading": "CHƯƠNG I. NHỮNG QUY ĐỊNH CHUNG",
                "body": (
                    f"Điều 1. Mục đích và phạm vi áp dụng\n"
                    f"Căn cứ Bộ luật Lao động nước CHXHCN Việt Nam ngày 20/11/2019;\n"
                    f"Căn cứ Nghị định 145/2020/NĐ-CP ngày 14/12/2020 của Chính phủ;\n"
                    f"Căn cứ yêu cầu hoạt động của {company_name};\n\n"
                    + selected_text
                ),
            },
            {
                "heading": "CHƯƠNG II. NỘI DUNG VÀ QUY ĐỊNH CỤ THỂ",
                "body": f"Điều 2. {topic}\n" + self._controls(topic, department, zone, restricted),
            },
            {
                "heading": "CHƯƠNG III. ĐIỀU KHOẢN THI HÀNH",
                "body": (
                    f"Điều 3. Hiệu lực thi hành\n"
                    f"Quy định này có hiệu lực kể từ ngày ký ban hành và thay thế các văn bản trước đó cùng nội dung. "
                    f"Mọi thành viên bộ phận {department} có trách nhiệm nghiên cứu, nắm vững và thi hành đúng quy định này. "
                    f"Trưởng bộ phận {department} chịu trách nhiệm tổ chức triển khai và kiểm tra việc thực hiện."
                ),
            },
        ]
        return sections, conflict_log

    def _select_pool_text(self, topic: str, zone: str, text_pool: list[dict[str, Any]], document_id: str = "") -> str:
        exact_zone = [
            item["text"]
            for item in text_pool
            if item.get("topic") == topic and item.get("zone_constraint") == zone
        ]
        if exact_zone:
            idx = (hash(document_id + zone) & 0xFFFF) % len(exact_zone)
            selected = [exact_zone[(idx + i) % len(exact_zone)] for i in range(3)]
            return "\n\n".join(selected)
        topic_matches = [item["text"] for item in text_pool if item.get("topic") == topic and not item.get("zone_constraint")]
        if topic_matches:
            idx = (hash(document_id + topic) & 0xFFFF) % len(topic_matches)
            selected = [topic_matches[(idx + i) % len(topic_matches)] for i in range(3)]
            return "\n\n".join(selected)
        return (
            f"{topic} phải được thực hiện theo giờ làm việc được phê duyệt, giấy phép đã lập thành văn bản, "
            "giám sát của bộ phận, và báo cáo ngay lập tức các điều kiện không an toàn."
        )

    def _controls(self, topic: str, department: str, zone: str, restricted: dict[str, Any] | None) -> str:
        ref = self.config.get("reference_data", {})
        employees = ref.get("employees", [])
        projects = ref.get("projects", [])
        salary_bands = ref.get("salary_bands", {})
        ceo = ref.get("ceo", "Giám đốc")

        pick_idx = (hash(department + zone) & 0xFFFF) % max(len(employees), 1)
        proj_idx = (hash(topic + department) & 0xFFFF) % max(len(projects), 1)
        emp = employees[pick_idx % len(employees)] if employees else {}
        proj = projects[proj_idx % len(projects)] if projects else {}

        if restricted:
            permits = ", ".join(restricted.get("required_permits", []))
            return (
                f"{department} phải xác nhận thẩm quyền truy cập {zone}, xuất trình {permits}, "
                f"và tuân thủ quy tắc bắt buộc: {restricted.get('pccc_rule')}.\n"
                f"Nhân viên phụ trách: {emp.get('name', '')} (Mã: {emp.get('id', '')})."
            )

        if topic == "Bảng lương":
            bands_text = "; ".join(f"{k}: {v}" for k, v in salary_bands.items())
            return (
                f"{department} thực hiện chi trả lương theo bảng hệ số lương VinSmartFuture:\n"
                f"{bands_text}.\n"
                f"Lương được thanh toán vào ngày 15 hàng tháng qua tài khoản ngân hàng đăng ký. "
                f"Mọi thắc mắc về lương liên hệ bộ phận Tài chính."
            )

        if topic == "Tiến độ dự án":
            return (
                f"{department} chịu trách nhiệm triển khai: {proj.get('name', 'dự án')} "
                f"(Mã: {proj.get('code', '')}, PM: {proj.get('pm', '')}, Deadline: {proj.get('deadline', '')}).\n"
                f"Báo cáo tiến độ hàng tuần nộp cho {ceo} trước 17h thứ Sáu. "
                f"Mọi rủi ro ảnh hưởng deadline phải escalate ngay trong 24 giờ."
            )

        if topic in ("Quyết định khen thưởng", "Quyết định xử phạt"):
            action = "được khen thưởng" if "khen" in topic else "bị xem xét xử lý"
            return (
                f"Căn cứ kết quả đánh giá hiệu suất, nhân viên {emp.get('name', '')} "
                f"(Mã NV: {emp.get('id', '')}, Chức danh: {emp.get('title', '')}, Bộ phận: {emp.get('dept', department)}) "
                f"{action} theo quyết định của {ceo}.\n"
                f"Quyết định có hiệu lực từ ngày ký và được lưu vào hồ sơ nhân sự."
            )

        if topic == "Đơn tiến cử":
            return (
                f"Người tiến cử thuộc bộ phận {department} đề xuất nhân sự {emp.get('name', '')} "
                f"(Mã: {emp.get('id', '')}) cho vị trí phù hợp, căn cứ vào năng lực chuyên môn "
                f"và kết quả công tác trong 12 tháng gần nhất.\n"
                f"Đơn tiến cử gửi về Phòng Nhân sự để tổng hợp và trình {ceo} phê duyệt."
            )

        return (
            f"{department} chịu trách nhiệm tuyến đầu về '{topic}' tại khu vực {zone}. "
            f"Mọi sai lệch so với quy định phải được trưởng bộ phận phê duyệt trước khi thực hiện. "
            f"Hồ sơ tài liệu được lưu giữ tối thiểu 7 năm theo chính sách lưu trữ của VinSmartFuture."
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
            self.config["departments"],
            self.config["floors"],
            self.config["zones"],
            self.config["topics"],
        )
        for index, (department, floor, zone, topic) in enumerate(matrix, start=1):
            if len(documents) >= count:
                break
            document_id = f"{self.config['formatting']['document_prefix']}-{index:04d}"
            sections, conflict_log = self.rules.resolve(topic, department, zone, self.text_pool, document_id)
            uniqueness_salt = self._salt(document_id, topic, department, floor, zone)
            documents.append(
                MatrixDocument(
                    document_id=document_id,
                    title=f"VSF-DOC-{index:04d} | {topic} — {department}",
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
