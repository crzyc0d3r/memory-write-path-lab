"""Stage 2 — EXTRACTION.

Turns raw conversation sentences into typed facts. Deterministic pattern
rules stand in for an LLM extractor so runs are reproducible; the property
under study is *where* structure is decided, not how clever the extractor
is. Note that entity types are assigned here, by the grammatical role a
name plays in the pattern — this is exactly the write-time decision the
flat store never makes.

Sentences that match no rule produce no typed fact (the flat store still
keeps their raw text; the graph store records them as unextracted).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .schemas import Entity, Fact


@dataclass
class Extraction:
    fact: Optional[Fact] = None  # a new assertion
    closes: Optional[tuple[str, str, str]] = None  # (relation, source, target) to invalidate


def _person(n: str) -> Entity: return Entity(name=n, etype="Person")
def _project(n: str) -> Entity: return Entity(name=n, etype="Project")
def _tool(n: str) -> Entity: return Entity(name=n, etype="Tool")
def _city(n: str) -> Entity: return Entity(name=n, etype="City")
def _status(n: str) -> Entity: return Entity(name=n, etype="Status")


RULES = [
    (re.compile(r"^(\w+) joined project (\w+)\.$"),
     lambda m, t: Extraction(fact=Fact(relation="WORKS_ON", source=_person(m[1]), target=_project(m[2]), valid_from=t))),
    (re.compile(r"^(\w+) left project (\w+)\.$"),
     lambda m, t: Extraction(closes=("WORKS_ON", m[1], m[2]))),
    (re.compile(r"^(\w+) lives in (\w+)\.$"),
     lambda m, t: Extraction(fact=Fact(relation="LIVES_IN", source=_person(m[1]), target=_city(m[2]), valid_from=t))),
    (re.compile(r"^(\w+) moved to (\w+)\.$"),
     lambda m, t: Extraction(fact=Fact(relation="LIVES_IN", source=_person(m[1]), target=_city(m[2]), valid_from=t))),
    (re.compile(r"^Project (\w+) uses (\w+)\.$"),
     lambda m, t: Extraction(fact=Fact(relation="USES", source=_project(m[1]), target=_tool(m[2]), valid_from=t))),
    (re.compile(r"^Project (\w+) switched to (\w+)\.$"),
     lambda m, t: Extraction(fact=Fact(relation="USES", source=_project(m[1]), target=_tool(m[2]), valid_from=t))),
    (re.compile(r"^Project (\w+) status is (\w+)\.$"),
     lambda m, t: Extraction(fact=Fact(relation="HAS_STATUS", source=_project(m[1]), target=_status(m[2]), valid_from=t))),
]


def extract(sentence: str, seq: int) -> Optional[Extraction]:
    for pattern, build in RULES:
        m = pattern.match(sentence.strip())
        if m:
            return build(m, seq)
    return None
