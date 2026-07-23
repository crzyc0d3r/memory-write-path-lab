"""Ingest one event stream into both write paths, then ask both the same
ten questions — current facts, updated facts, and cross-session joins.

Usage: python bench.py [--dump-graph]
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Callable, Optional

from src.extractor import extract
from src.flat_store import FlatStore
from src.graph_store import GraphStore
from src.stream import events


@dataclass
class Query:
    text: str                                  # what the flat store gets
    gold: list[str]                            # expected answer entities
    graph_fn: Callable[[GraphStore], list[str]]  # typed query for the graph
    prev_fn: Optional[Callable[[GraphStore], list[str]]] = None  # superseded values


QUERIES: list[Query] = [
    Query("Dana lives in which city?", ["Lisbon"],
          lambda g: g.value_of("LIVES_IN", "Dana"),
          lambda g: g.previous_values("LIVES_IN", "Dana")),
    Query("What is the current status of project Atlas?", ["live"],
          lambda g: g.value_of("HAS_STATUS", "Atlas"),
          lambda g: g.previous_values("HAS_STATUS", "Atlas")),
    Query("Project Atlas uses which tool?", ["DuckDB"],
          lambda g: g.value_of("USES", "Atlas"),
          lambda g: g.previous_values("USES", "Atlas")),
    Query("Who works on project Atlas?", ["Dana", "Sara"],
          lambda g: g.members("Atlas")),
    Query("Who works on project Beacon?", ["Miguel", "Priya"],
          lambda g: g.members("Beacon")),
    Query("Miguel lives in which city?", ["Porto"],
          lambda g: g.value_of("LIVES_IN", "Miguel")),
    Query("Which cities are home to people working on project Atlas?", ["Lisbon", "Oslo"],
          lambda g: g.cities_of_members("Atlas")),
    Query("Who works on a project that uses Redis?", ["Miguel", "Priya"],
          lambda g: g.people_on_projects_using("Redis")),
    Query("Which tool did project Atlas use before switching?", ["Postgres"],
          lambda g: g.previous_values("USES", "Atlas")),
    Query("What is the status of project Beacon?", ["design"],
          lambda g: g.value_of("HAS_STATUS", "Beacon")),
]


def ingest() -> tuple[FlatStore, GraphStore]:
    flat, graph = FlatStore(), GraphStore()
    for seq, session, sentence in events():
        flat.write(session, sentence, seq)
        graph.write(extract(sentence, seq), sentence, seq)
    return flat, graph


def run(verbose: bool = True) -> dict:
    flat, graph = ingest()
    flat_correct = graph_correct = stale = 0
    rows = []
    for q in QUERIES:
        g_ans = q.graph_fn(graph)
        g_ok = sorted(g_ans) == sorted(q.gold)
        graph_correct += g_ok

        chunk = flat.answer(q.text)
        f_ok = all(gold.lower() in chunk.lower() for gold in q.gold)
        flat_correct += f_ok
        f_stale = False
        if not f_ok and q.prev_fn is not None:
            f_stale = any(prev.lower() in chunk.lower() for prev in q.prev_fn(graph))
        stale += f_stale
        rows.append((q.text, ", ".join(q.gold), ", ".join(g_ans) or "-", g_ok, chunk, f_ok, f_stale))

    if verbose:
        for text, gold, g_ans, g_ok, chunk, f_ok, f_stale in rows:
            print(f"Q: {text}")
            print(f"   gold : {gold}")
            print(f"   graph: {g_ans:<40} {'ok' if g_ok else 'WRONG'}")
            flat_flag = "ok" if f_ok else ("STALE (hallucination of the past)" if f_stale else "WRONG")
            print(f"   flat : {chunk:<40} {flat_flag}")
        print(f"\ntyped graph store : {graph_correct}/{len(QUERIES)}")
        print(f"flat chunk store  : {flat_correct}/{len(QUERIES)}   (stale answers: {stale})")
        print("\nSame stream, same extractor budget — the difference is decided at write time.")
    return {"graph": graph_correct, "flat": flat_correct, "stale": stale}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump-graph", action="store_true", help="print every edge with its validity window")
    args = ap.parse_args()
    result = run()
    if args.dump_graph:
        _, graph = ingest()
        print("\nedge audit trail:")
        for line in graph.dump():
            print("  " + line)
    assert result["graph"] == len(QUERIES)


if __name__ == "__main__":
    main()
