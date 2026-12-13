from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATE = "2026-12-10"
FIRST_DATE = "2026-12-04"


def load_settings(root):
    return yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
