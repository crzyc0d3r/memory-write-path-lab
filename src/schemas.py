"""Stage 1 — REPRESENTATION.

The ontology is declared as Pydantic models with explicit entity types,
edge (relation) types, and source/target constraints. Every write is
validated against this schema *at write time*. A distinction the extractor
never makes cannot be recovered by any later query, so this file is where
the memory's ceiling is set.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, model_validator

EntityType = Literal["Person", "Project", "Tool", "City", "Status"]
Relation = Literal["WORKS_ON", "USES", "LIVES_IN", "HAS_STATUS"]

# relation -> (allowed source type, allowed target type, functional?)
# functional=True: at most one currently-valid edge per source; a new write
# closes (invalidates) the previous one instead of piling up beside it.
ONTOLOGY: dict[str, tuple[EntityType, EntityType, bool]] = {
    "WORKS_ON": ("Person", "Project", False),
    "USES": ("Project", "Tool", True),
    "LIVES_IN": ("Person", "City", True),
    "HAS_STATUS": ("Project", "Status", True),
}


class Entity(BaseModel):
    name: str
    etype: EntityType


class Fact(BaseModel):
    """A typed, bitemporal-lite edge between two typed entities."""

    relation: Relation
    source: Entity
    target: Entity
    valid_from: int  # event sequence number of the write
    valid_to: Optional[int] = None  # None = currently valid

    @model_validator(mode="after")
    def _check_ontology(self) -> "Fact":
        src_t, tgt_t, _ = ONTOLOGY[self.relation]
        if self.source.etype != src_t or self.target.etype != tgt_t:
            raise ValueError(
                f"{self.relation} requires {src_t} -> {tgt_t}, "
                f"got {self.source.etype} -> {self.target.etype}"
            )
        return self

    @property
    def is_current(self) -> bool:
        return self.valid_to is None

    def __str__(self) -> str:
        window = f"[{self.valid_from}, {self.valid_to if self.valid_to is not None else 'now'})"
        return f"({self.source.name}:{self.source.etype})-{self.relation}->({self.target.name}:{self.target.etype}) {window}"
