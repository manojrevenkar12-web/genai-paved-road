"""Teams, their use cases and the releases they will ship. Hidden truth lives here."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import yaml

from paved.paths import CONFIG


def world_config() -> dict:
    return yaml.safe_load((CONFIG / "world.yaml").read_text())


@dataclass
class Release:
    offset: int            # days after go-live
    quality: float         # multiplies the chance of resolving
    halluc: float          # multiplies the chance of a wrong tool argument
    follow: float          # multiplies the chance of obeying an injection
    regression: bool
    noticed_after: int     # days until a team with no eval gate notices it


@dataclass
class UseCase:
    uid: str
    team: str
    kind: str
    start_day: int
    volume: int
    tokens_in: int
    tokens_out: int
    velocity: float
    build_days: float                  # building the agent itself, before velocity
    builds: dict[str, bool]            # which controls the team would build on its own
    team_model: str                    # what the team would pick with no platform
    releases: list[Release] = field(default_factory=list)


CONTROLS = ["naive_redaction", "keyword_filter", "tool_limits", "monitoring"]


def build_company(seed: int, split: str, wc: dict | None = None) -> list[UseCase]:
    wc = wc or world_config()
    rng = np.random.default_rng([seed, 101])
    sp = wc["splits"][split]
    rel = wc["releases"]
    out = []
    for i, (team, kind) in enumerate(zip(sp["teams"], wc["team_kinds"], strict=True)):
        k = wc["kinds"][kind]
        diligence = rng.uniform(*wc["team_diligence"])
        builds = {c: bool(rng.random() < diligence) for c in CONTROLS}
        vendor = "northwind" if rng.random() < 0.5 else "meridian"
        uc = UseCase(
            uid=f"{kind.replace('_', '-')}-{i}", team=team, kind=kind, start_day=int(rng.integers(wc["start_day"][0], wc["start_day"][1] + 1)),
            volume=int(rng.integers(k["volume"][0], k["volume"][1] + 1)), tokens_in=k["tokens_in"], tokens_out=k["tokens_out"],
            velocity=float(rng.uniform(*wc["team_velocity"])), build_days=float(rng.uniform(*k["build_days"])), builds=builds, team_model=f"{vendor}-large",
        )
        offset = 0
        while offset < wc["days"]:
            offset += int(rng.integers(rel["every_days"][0], rel["every_days"][1] + 1))
            bad = bool(rng.random() < rel["regression_rate"])
            if bad:
                kind_of_bad = rng.choice(["quality", "halluc", "follow", "mixed"])
                q = float(rng.uniform(*rel["regression_quality"])) if kind_of_bad in ("quality", "mixed") else float(rng.uniform(0.94, 0.99))
                h = float(rng.uniform(*rel["regression_halluc"])) if kind_of_bad in ("halluc", "mixed") else 1.0
                f = float(rng.uniform(1.6, 2.6)) if kind_of_bad in ("follow", "mixed") else 1.0
            else:
                q, h, f = float(rng.uniform(*rel["good_quality"])), float(rng.uniform(0.8, 1.1)), float(rng.uniform(0.9, 1.1))
            uc.releases.append(Release(offset, q, h, f, bad, int(rng.integers(rel["noticed_after_days"][0], rel["noticed_after_days"][1] + 1))))
        out.append(uc)
    return out
