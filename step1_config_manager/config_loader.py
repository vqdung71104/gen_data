#!/usr/bin/env python3
"""Centralized configuration loader for the document pipeline."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger("config_loader")


class ConfigError(ValueError):
    """Raised when the master configuration is missing required data."""


@dataclass(frozen=True)
class PipelineConfig:
    """Typed wrapper around the master configuration dictionary."""

    path: Path
    data: dict[str, Any]

    @property
    def output_root(self) -> Path:
        return self.path.parent.parent / "output"

    @property
    def sample_count(self) -> int:
        return int(self.data["generation"]["sample_count"])

    @property
    def full_count(self) -> int:
        return int(self.data["generation"]["full_count"])

    def restricted_zone(self, zone: str) -> dict[str, Any] | None:
        return self.data.get("restricted_zones", {}).get(zone)

    def summary(self) -> str:
        return (
            f"{self.data['corporation']['name']} | "
            f"departments={len(self.data['departments'])}, "
            f"topics={len(self.data['topics'])}, "
            f"zones={len(self.data['zones'])}, "
            f"sample={self.sample_count}, full={self.full_count}"
        )


class ConfigLoader:
    """Loads, validates, and exposes master configuration values."""

    REQUIRED_TOP_LEVEL = {
        "corporation",
        "work_hours",
        "departments",
        "floors",
        "zones",
        "topics",
        "policy_parameters",
        "restricted_zones",
        "formatting",
        "generation",
    }

    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path or Path(__file__).with_name("master_config.json")

    def load(self) -> PipelineConfig:
        LOGGER.debug("Loading configuration from %s", self.config_path)
        if not self.config_path.exists():
            raise ConfigError(f"Configuration file not found: {self.config_path}")
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Invalid JSON in {self.config_path}: {exc}") from exc
        config = PipelineConfig(path=self.config_path, data=data)
        self.validate(config)
        return config

    def validate(self, config: PipelineConfig) -> None:
        missing = self.REQUIRED_TOP_LEVEL.difference(config.data)
        if missing:
            raise ConfigError(f"Missing top-level config sections: {sorted(missing)}")

        for section in ("departments", "floors", "zones", "topics"):
            value = config.data.get(section)
            if not isinstance(value, list) or not value:
                raise ConfigError(f"Config section '{section}' must be a non-empty list")

        generation = config.data["generation"]
        if int(generation["sample_count"]) <= 0 or int(generation["full_count"]) <= 0:
            raise ConfigError("Generation counts must be positive")
        if int(generation["full_count"]) < int(generation["sample_count"]):
            raise ConfigError("full_count must be greater than or equal to sample_count")

        phong_may_chu = config.data["restricted_zones"].get("Phong_May_Chu", {})
        if phong_may_chu.get("pccc_rule") != "Nghiêm cấm truy cập trái phép vào hệ thống máy chủ":
            raise ConfigError("Phong_May_Chu.pccc_rule is not the required hard parameter")
        if "Vận hành" not in phong_may_chu.get("authorized_departments", []):
            raise ConfigError("Phong_May_Chu.authorized_departments must include Vận hành")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate and inspect master_config.json")
    parser.add_argument("--config", type=Path, default=None, help="Path to master_config.json")
    parser.add_argument("--validate", action="store_true", help="Validate the configuration")
    parser.add_argument("--print-summary", action="store_true", help="Print a compact configuration summary")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(name)s: %(message)s")
    try:
        config = ConfigLoader(args.config).load()
        if args.validate:
            LOGGER.info("Configuration validation passed")
        if args.print_summary or not args.validate:
            print(config.summary())
    except ConfigError as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
