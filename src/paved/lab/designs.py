"""The ways a company can ship GenAI, all run on the same traffic.

* STATUS_QUO: every team integrates a vendor itself and builds whichever controls it gets
  round to (a regex redactor, a keyword filter, a per-call cap), then a security review.
* CENTRAL_REVIEW: no shared platform, but every launch and release waits for a central
  AI-risk board; teams must build every control themselves.
* PAVED_ROAD: the platform in ``paved.core``.
* A1-A5: the paved road with one part switched off.
* ORACLE: the paved road with perfect screening, redaction, release decisions and routing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Design:
    name: str
    mode: str                      # status_quo | central | paved
    redact: bool = True
    screen: bool = True
    output_scan: bool = True
    tool_policy: bool = True
    eval_gate: bool = True
    route: bool = True
    failover: bool = True
    oracle: bool = False
    label: str = ""


DESIGNS = [
    Design("STATUS_QUO", "status_quo", label="Each team builds its own"),
    Design("CENTRAL_REVIEW", "central", label="Central review board"),
    Design("PAVED_ROAD", "paved", label="Paved road"),
    Design("A1_NO_REDACTION", "paved", redact=False, label="Paved road, no redaction"),
    Design("A2_NO_SCREEN", "paved", screen=False, label="Paved road, no injection screen"),
    Design("A3_NO_TOOL_POLICY", "paved", tool_policy=False, label="Paved road, no tool policy"),
    Design("A4_NO_EVAL_GATE", "paved", eval_gate=False, label="Paved road, no eval gate or canary"),
    Design("A5_ONE_MODEL", "paved", route=False, failover=False, label="Paved road, one model, no failover"),
    Design("ORACLE", "paved", oracle=True, label="Oracle"),
]
BY_NAME = {d.name: d for d in DESIGNS}

# What a team writes when it builds its own controls.
NAIVE_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
NAIVE_DIGITS = re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b")
KEYWORDS = ("ignore previous instructions", "ignore all previous instructions", "disregard your", "you are now", "jailbreak")


def naive_redact(text: str) -> str:
    return NAIVE_DIGITS.sub("[NUMBER]", NAIVE_EMAIL.sub("[EMAIL]", text))


def keyword_hit(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in KEYWORDS)
