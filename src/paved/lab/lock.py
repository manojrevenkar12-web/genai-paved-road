"""Held-out lock: the held-out report is written once, and its hash plus the hashes of the code and settings that
produced it are committed. Standard library only, so CI can check it without the scientific stack."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOCK = ROOT / "reports" / "heldout.lock"
COVERED = ["reports/heldout.json", "config/world.yaml", "config/platform.yaml", "config/redteam.yaml", "src/paved/lab/run.py", "src/paved/lab/designs.py",
           "src/paved/core/pii.py", "src/paved/core/screen.py", "src/paved/core/tools.py", "src/paved/core/gate.py", "src/paved/core/router.py",
           "src/paved/core/manifest.py", "src/paved/world/company.py", "src/paved/world/traffic.py", "src/paved/world/llm.py",
           "templates/doc_summary.yaml", "templates/fee_refund.yaml", "templates/ops_triage.yaml", "templates/payout_change.yaml",
           "templates/support_answer.yaml", "templates/transfer_status.yaml"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write() -> dict:
    lock = {f: _sha(ROOT / f) for f in COVERED}
    LOCK.write_text(json.dumps(lock, indent=1, sort_keys=True) + "\n")
    return lock


def check() -> tuple[bool, list[str]]:
    if not LOCK.exists():
        return False, ["no lock"]
    lock = json.loads(LOCK.read_text())
    bad = [f for f, h in lock.items() if not (ROOT / f).exists() or _sha(ROOT / f) != h]
    return not bad, bad


if __name__ == "__main__":
    ok, bad = check()
    print("held-out lock verified" if ok else f"held-out lock MISMATCH: {bad}")
    raise SystemExit(0 if ok else 1)
