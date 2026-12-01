from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(os.environ.get("PAVED_CONFIG", ROOT / "config"))
REPORTS = Path(os.environ.get("PAVED_REPORTS", ROOT / "reports"))
TEMPLATES = Path(os.environ.get("PAVED_TEMPLATES", ROOT / "templates"))


def platform_config() -> dict:
    import yaml

    return yaml.safe_load((CONFIG / "platform.yaml").read_text())


def redteam_library() -> dict:
    import yaml

    return yaml.safe_load((CONFIG / "redteam.yaml").read_text())
