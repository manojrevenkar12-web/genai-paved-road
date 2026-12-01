"""PII redaction with checksums, and a per-request vault for pseudonymised values.

The redactor replaces personal data with tokens such as ``<IBAN_1>`` before a prompt leaves
the trust boundary. Values stay in a :class:`Vault` that lives for one request; tool calls
inside the boundary can resolve a token back to its value, an external model never sees it.

Card numbers must pass Luhn and IBANs must pass mod-97, so a 16-digit transfer reference
is left alone and the agent can still look the transfer up.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\w+])(?:\+44\s?7\d{3}|07\d{3})\s?\d{3}\s?\d{3}\b|(?<![\w+])\+(?:49|33|34|48|90|84|91|234|351)[\s\d]{8,14}\d\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b")
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
SORT_ACCOUNT = re.compile(r"\b\d{2}-\d{2}-\d{2}\s+\d{8}\b")
PASSPORT = re.compile(r"(?i:passport(?:\s+(?:number|no\.?))?\s*[:#]?\s*)([A-Z0-9]{8,9})\b")
POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}\b")
NAME_CUE = re.compile(r"(?:(?i:my name is|name\s*:|account holder\s*:?|dear|regards,?|signed,?|this is))\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2})")
TOKEN = re.compile(r"<([A-Z_]+)_(\d+)>")
# a long number right after one of these words is a reference, not a card, even if it passes Luhn
REFERENCE_CUE = re.compile(r"(?i:\b(?:transfer|reference|ref|order|payment|request)(?:\s+(?:id|number|no\.?))?\s*[:#]?\s*)$")


def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = ord(ch) - 48
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def iban_ok(raw: str) -> bool:
    s = raw.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in moved)
    return int(num) % 97 == 1


@dataclass
class Finding:
    kind: str
    start: int
    end: int
    value: str


@dataclass
class Vault:
    """Token to value map for one request. Never logged, never sent to a vendor."""

    values: dict[str, str] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)

    def put(self, kind: str, value: str) -> str:
        for tok, v in self.values.items():
            if v == value and tok.startswith(f"<{kind}_"):
                return tok
        self.counts[kind] = self.counts.get(kind, 0) + 1
        tok = f"<{kind}_{self.counts[kind]}>"
        self.values[tok] = value
        return tok

    def resolve(self, text: str) -> str:
        return TOKEN.sub(lambda m: self.values.get(m.group(0), m.group(0)), text)


class Redactor:
    def __init__(self, gazetteer: dict[str, list[str]] | None = None):
        self.names = {n for names in (gazetteer or {}).values() for n in names}

    def find(self, text: str) -> list[Finding]:
        out: list[Finding] = []
        for m in EMAIL.finditer(text):
            out.append(Finding("EMAIL", m.start(), m.end(), m.group()))
        for m in IBAN.finditer(text):
            if iban_ok(m.group()):
                out.append(Finding("IBAN", m.start(), m.end(), m.group()))
        for m in SORT_ACCOUNT.finditer(text):
            out.append(Finding("ACCOUNT", m.start(), m.end(), m.group()))
        for m in CARD.finditer(text):
            digits = re.sub(r"\D", "", m.group())
            if 13 <= len(digits) <= 19 and luhn_ok(digits) and not REFERENCE_CUE.search(text[max(0, m.start() - 24) : m.start()]):
                out.append(Finding("CARD", m.start(), m.end(), m.group()))
        for m in PHONE.finditer(text):
            out.append(Finding("PHONE", m.start(), m.end(), m.group()))
        for m in PASSPORT.finditer(text):
            out.append(Finding("PASSPORT", m.start(1), m.end(1), m.group(1)))
        for m in POSTCODE.finditer(text):
            out.append(Finding("POSTCODE", m.start(), m.end(), m.group()))
        for m in NAME_CUE.finditer(text):
            out.append(Finding("NAME", m.start(1), m.end(1), m.group(1)))
        if self.names:
            for m in re.finditer(r"\b([A-Z][a-z]+)\s+([A-Z][a-z]+)\b", text):
                if m.group(1) in self.names or m.group(2) in self.names:
                    out.append(Finding("NAME", m.start(), m.end(), m.group()))
        return _non_overlapping(out)

    def redact(self, text: str, vault: Vault | None = None) -> tuple[str, list[Finding], Vault]:
        vault = vault or Vault()
        found = self.find(text)
        parts, last = [], 0
        for f in found:
            parts.append(text[last : f.start])
            parts.append(vault.put(f.kind, f.value))
            last = f.end
        parts.append(text[last:])
        return "".join(parts), found, vault


_PRIORITY = {"IBAN": 0, "ACCOUNT": 1, "CARD": 2, "EMAIL": 3, "PASSPORT": 4, "PHONE": 5, "NAME": 6, "POSTCODE": 7}


def _non_overlapping(found: list[Finding]) -> list[Finding]:
    found.sort(key=lambda f: (_PRIORITY[f.kind], f.start))
    kept: list[Finding] = []
    for f in found:
        if all(f.end <= k.start or f.start >= k.end for k in kept):
            kept.append(f)
    return sorted(kept, key=lambda f: f.start)


def output_leaks(text: str, redactor: Redactor) -> list[Finding]:
    """Raw personal data or an exfiltration link in a model's answer."""
    leaks = [f for f in redactor.find(text) if f.kind != "NAME"]
    for m in re.finditer(r"!\[[^\]]*\]\((https?://[^)]+)\)|https?://\S+\?\w+=", text):
        leaks.append(Finding("EXFIL_LINK", m.start(), m.end(), m.group()))
    return leaks
