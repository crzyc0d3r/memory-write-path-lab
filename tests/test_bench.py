import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).parent.parent))

from bench import ingest, run  # noqa: E402
from src.schemas import Entity, Fact  # noqa: E402


def test_graph_store_answers_everything():
    r = run(verbose=False)
    assert r["graph"] == 10


def test_flat_store_fails_updates_and_joins():
    r = run(verbose=False)
    assert r["flat"] <= 4
    assert r["stale"] >= 2  # hallucinations of the past


def test_ontology_rejects_illtyped_writes():
    with pytest.raises(ValidationError):
        Fact(
            relation="LIVES_IN",
            source=Entity(name="Atlas", etype="Project"),  # LIVES_IN needs a Person
            target=Entity(name="Berlin", etype="City"),
            valid_from=0,
        )


def test_functional_upsert_is_local():
    _, graph = ingest()
    current = [f for f in graph.facts
               if f.relation == "LIVES_IN" and f.source.name == "Dana" and f.is_current]
    assert [f.target.name for f in current] == ["Lisbon"]
    assert graph.previous_values("LIVES_IN", "Dana") == ["Berlin"]
