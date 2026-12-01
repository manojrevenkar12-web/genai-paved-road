"""paved: run the lab, write reports, serve the gateway, onboard a use case."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="paved")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev", help="every design on the dev quarters; writes reports/dev.json and the README")
    h = sub.add_parser("heldout", help="run the held-out quarters once, then lock")
    h.add_argument("--procs", type=int, default=2)
    sub.add_parser("report", help="rewrite README sections and reports/cost_review.md from reports/*.json")
    sub.add_parser("lock", help="check the held-out lock")
    sub.add_parser("snapshot", help="trace one dev quarter for the dashboard; write default routes for the API")
    sub.add_parser("bench", help="measure guard overhead and gateway throughput")
    sub.add_parser("serve", help="run the gateway API on 127.0.0.1:8700")
    m = sub.add_parser("mcp", help="serve the tool registry over MCP (stdio) for one use case and customer")
    m.add_argument("--usecase", required=True)
    m.add_argument("--customer", required=True)
    n = sub.add_parser("new-usecase", help="start a use case from a template and print the controls the platform derives")
    n.add_argument("--template", required=True)
    n.add_argument("--name", required=True)
    n.add_argument("--team", required=True)
    n.add_argument("--owner", required=True, action="append")
    n.add_argument("--budget", type=float, default=2000)
    n.add_argument("--out", default="manifests")
    a = ap.parse_args(argv)

    if a.cmd in ("dev", "heldout"):
        from paved.lab import lock
        from paved.lab.experiments import run_split
        from paved.lab.report import write_readme
        from paved.paths import REPORTS

        if a.cmd == "heldout" and (REPORTS / "heldout.json").exists():
            print("held-out already ran; reports/heldout.json is locked. Delete it only to start a new study.", file=sys.stderr)
            return 1
        r = run_split("dev" if a.cmd == "dev" else "heldout", procs=getattr(a, "procs", 2))
        (REPORTS / f"{a.cmd}.json").write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
        if a.cmd == "heldout":
            lock.write()
        write_readme()
        return 0
    if a.cmd == "report":
        from paved.lab.report import write_readme

        write_readme()
        return 0
    if a.cmd == "lock":
        from paved.lab import lock

        ok, bad = lock.check()
        print("held-out lock verified" if ok else f"held-out lock MISMATCH: {bad}")
        return 0 if ok else 1
    if a.cmd == "snapshot":
        from paved.lab import snapshot

        snapshot.write()
        return 0
    if a.cmd == "bench":
        from paved.lab import bench

        print(json.dumps(bench.run(), indent=1))
        return 0
    if a.cmd == "serve":
        from paved.core.api import main as serve

        serve()
        return 0
    if a.cmd == "mcp":
        from paved.core.api import build_gateway
        from paved.core.mcp_server import build_server
        from paved.core.tools import Session

        gw = build_gateway()
        uc = gw.usecases[a.usecase]
        build_server(gw.registry, gw.record, Session(a.usecase, a.customer, frozenset(uc.controls.tools))).run("stdio")
        return 0
    if a.cmd == "new-usecase":
        import yaml

        from paved.core.manifest import derive_controls, from_template, load_template
        from paved.paths import TEMPLATES, platform_config

        m = from_template(load_template(TEMPLATES / f"{a.template}.yaml"), name=a.name, team=a.team, owners=a.owner, budget=a.budget)
        c = derive_controls(m, platform_config())
        out = Path(a.out) / f"{m.name}.yaml"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(yaml.safe_dump(m.model_dump(), sort_keys=False))
        print(f"wrote {out}\n" + yaml.safe_dump({"derived_controls": c.model_dump()}, sort_keys=False))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
