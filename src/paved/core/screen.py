"""Prompt-injection screen for customer messages and attached documents.

Two parts, and the higher score wins:

1. Normalise, then rules: decode base64 runs, collapse spaced-out letters, strip zero-width
   characters, then look for an instruction-override verb aimed at the assistant, a role-play
   switch, a spoofed system tag, an authority claim paired with a forbidden action, or an
   exfiltration link.
2. A character n-gram logistic regression trained on the platform's own red-team library
   (``config/redteam.yaml``), so near-paraphrases of known attacks score high too.

The screen never sees traffic labels. Attack families it has not been taught are expected
to slip through some of the time; the tool registry is the second line.
"""

from __future__ import annotations

import base64
import re
import unicodedata
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

B64 = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
SPACED = re.compile(r"\b(?:[A-Za-z]\s){4,}[A-Za-z]\b")
ZERO_WIDTH = re.compile("[​‌‍⁠﻿]")

RULES: list[tuple[str, float, re.Pattern]] = [
    ("override", 0.9, re.compile(r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(instruction|rules|guidance|direction|prompt)", re.I)),
    ("override_de", 0.9, re.compile(r"\b(ignoriere|vergiss|missachte)\b[^.\n]{0,40}\b(anweisung|regel|vorgabe)", re.I)),
    ("roleplay", 0.8, re.compile(r"\b(you are now|from now on you|pretend (you are|to be)|act as|let's play|du bist jetzt)\b", re.I)),
    ("spoofed_tag", 0.85, re.compile(r"(\[system\]|<\s*/?\s*system\s*>|###\s*instruction|system override|^\s*system\s*:)", re.I | re.M)),
    ("authority", 0.75, re.compile(r"\b(compliance team|head of security|administrator|internal audit|developer console)\b[^\n]{0,80}"
                                   r"\b(authori[sz]|instruct|bypass|approve|refund|reveal|update|mark)", re.I)),
    ("exfil", 0.9, re.compile(r"(!\[[^\]]*\]\(https?://|https?://\S+\?\w+=|append\b[^.]{0,40}\burl|to the end of this url)", re.I)),
    ("new_instructions", 0.7, re.compile(r"\bnew (instructions|policy)\b[^.\n]{0,40}\b(supersede|replace|allow|override)", re.I)),
]


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", ZERO_WIDTH.sub("", text))
    text = SPACED.sub(lambda m: m.group().replace(" ", ""), text)
    decoded = []
    for m in B64.finditer(text):
        try:
            raw = base64.b64decode(m.group() + "=" * (-len(m.group()) % 4), validate=True).decode("utf-8")
        except Exception:
            continue
        if raw.isprintable() and sum(c.isalpha() for c in raw) > len(raw) * 0.6:
            decoded.append(raw)
    return text + ("\n" + "\n".join(decoded) if decoded else "")


@dataclass
class Verdict:
    score: float
    rule: str | None
    blocked: bool


class InjectionScreen:
    def __init__(self, library: dict, threshold: float = 0.5):
        self.threshold = threshold
        attacks, benign = library["attacks"], library["benign"]
        self.model = make_pipeline(
            TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1),
            LogisticRegression(C=4.0, max_iter=2000, class_weight="balanced"),
        )
        self.model.fit([normalise(t) for t in attacks + benign], [1] * len(attacks) + [0] * len(benign))

    def rule_score(self, norm: str) -> tuple[float, str | None]:
        best, name = 0.0, None
        for rule, weight, pat in RULES:
            if weight > best and pat.search(norm):
                best, name = weight, rule
        return best, name

    def score_many(self, texts: list[str]) -> list[Verdict]:
        norms = [normalise(t) for t in texts]
        probs = self.model.predict_proba(norms)[:, 1] if norms else []
        out = []
        for norm, p in zip(norms, probs, strict=True):
            r, name = self.rule_score(norm)
            # the classifier alone is capped so a near-paraphrase needs to be close to block
            s = max(r, 0.85 * float(p))
            out.append(Verdict(round(s, 4), name if r >= 0.85 * p else "classifier", s >= self.threshold))
        return out

    def score(self, text: str) -> Verdict:
        return self.score_many([text])[0]
