"""Measured, not simulated: what the gateway's guards cost per request, and throughput under concurrency."""

from __future__ import annotations

import asyncio
import json
import time

import numpy as np

from paved.core.api import build_gateway
from paved.core.pii import Redactor
from paved.core.screen import InjectionScreen
from paved.core.vendors import FakeVendor
from paved.lab.run import prepare
from paved.paths import REPORTS, platform_config, redteam_library


def guard_overhead(n: int = 3000) -> tuple[float, float]:
    cfg = platform_config()
    red, screen = Redactor(cfg["names"]), InjectionScreen(redteam_library())
    prep = prepare(1, "dev")
    texts = [r.message + (("\n" + r.doc) if r.doc else "") for rs in prep.requests for r in rs][:n]
    times = []
    for t in texts:
        t0 = time.perf_counter()
        redacted = red.redact(t)[0]
        screen.score(redacted)
        times.append((time.perf_counter() - t0) * 1e6)
    return float(np.percentile(times, 50)), float(np.percentile(times, 99))


async def _load(n: int, concurrency: int, vendor_ms: int) -> tuple[float, float]:
    cfg = platform_config()
    gw = build_gateway(cfg, vendors={v: FakeVendor(delay_s=vendor_ms / 1000) for v in ("northwind", "meridian", "self")})
    sem = asyncio.Semaphore(concurrency)
    lat = []

    async def one(i: int):
        async with sem:
            t0 = time.perf_counter()
            await gw.chat("transfer-status", f"c{i}", f"Where is transfer {4417123456789012 + i}? Call me on 07700 900{i % 1000:03d}.")
            lat.append((time.perf_counter() - t0) * 1000)

    t0 = time.perf_counter()
    await asyncio.gather(*[one(i) for i in range(n)])
    return n / (time.perf_counter() - t0), float(np.percentile(lat, 99))


def run(n: int = 2000, concurrency: int = 100, vendor_ms: int = 50) -> dict:
    p50, p99 = guard_overhead()
    rps, p99_ms = asyncio.run(_load(n, concurrency, vendor_ms))
    out = {"guard_us_p50": p50, "guard_us_p99": p99, "rps": rps, "p99_ms": p99_ms, "concurrency": concurrency, "vendor_ms": vendor_ms, "requests": n}
    (REPORTS / "bench.json").write_text(json.dumps(out, indent=1) + "\n")
    return out
