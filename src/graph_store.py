"""Stages 3 & 4 — RETRIEVAL and MAINTENANCE for the typed write path.

Structure is added as memory is written: every fact arrives typed and
schema-validated, functional relations upsert (the superseded edge is
closed with `valid_to`, not deleted), and explicit "left/ended" events
invalidate edges. Maintenance is *local* — an update touches exactly the
edges it supersedes, never the whole store.

Retrieval then has something real to rank: current edges are filtered with
`valid_to is None`, history queries read the closed ones, and multi-hop
questions are edge joins instead of a hunt for one chunk that happens to
mention everything.
"""
from __future__ import annotations

from .extractor import Extraction
from .schemas import ONTOLOGY, Fact


class GraphStore:
    def __init__(self) -> None:
        self.facts: list[Fact] = []
        self.unextracted: list[str] = []

    # -- write path: validate, upsert, invalidate -------------------------
    def write(self, extraction: Extraction | None, raw_text: str, seq: int) -> None:
        if extraction is None:
            self.unextracted.append(raw_text)
            return
        if extraction.closes is not None:
            rel, src, tgt = extraction.closes
            self._close(rel, src, tgt, at=seq)
            return
        fact = extraction.fact
        assert fact is not None
        _, _, functional = ONTOLOGY[fact.relation]
        if functional:
            # local maintenance: close the currently-valid edge for this source
            for f in self._current(relation=fact.relation, source=fact.source.name):
                f.valid_to = seq
        self.facts.append(fact)

    def _close(self, relation: str, source: str, target: str, at: int) -> None:
        for f in self._current(relation=relation, source=source):
            if f.target.name == target:
                f.valid_to = at

    def _current(self, relation: str | None = None, source: str | None = None) -> list[Fact]:
        return [
            f for f in self.facts
            if f.is_current
            and (relation is None or f.relation == relation)
            and (source is None or f.source.name == source)
        ]

    # -- read path: typed queries over current edges ----------------------
    def value_of(self, relation: str, source: str) -> list[str]:
        """Current target(s) of a relation for a source entity."""
        return sorted(f.target.name for f in self._current(relation, source))

    def members(self, project: str) -> list[str]:
        return sorted(
            f.source.name for f in self._current("WORKS_ON") if f.target.name == project
        )

    def previous_values(self, relation: str, source: str) -> list[str]:
        """History: superseded targets, oldest first."""
        closed = [
            f for f in self.facts
            if f.relation == relation and f.source.name == source and not f.is_current
        ]
        return [f.target.name for f in sorted(closed, key=lambda f: f.valid_from)]

    # -- multi-hop joins ---------------------------------------------------
    def cities_of_members(self, project: str) -> list[str]:
        return sorted({
            city for person in self.members(project)
            for city in self.value_of("LIVES_IN", person)
        })

    def people_on_projects_using(self, tool: str) -> list[str]:
        projects = {
            f.source.name for f in self._current("USES") if f.target.name == tool
        }
        return sorted({p for proj in projects for p in self.members(proj)})

    # -- audit -------------------------------------------------------------
    def dump(self) -> list[str]:
        return [str(f) for f in self.facts]
