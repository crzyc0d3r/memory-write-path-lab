"""A scripted multi-session conversation stream with fact updates.

Three sessions; several facts change between them (a move, a tool switch,
a status change, a team change). Both stores ingest exactly the same
sentences in the same order — the only difference is the write path.
"""
from __future__ import annotations

SESSIONS: list[tuple[str, list[str]]] = [
    ("session-1", [
        "Dana joined project Atlas.",
        "Dana lives in Berlin.",
        "Project Atlas uses Postgres.",
        "Project Atlas status is planning.",
        "Miguel joined project Atlas.",
        "Miguel lives in Porto.",
        "The standup ran long and mostly covered vacation planning.",
    ]),
    ("session-2", [
        "Dana moved to Lisbon.",
        "Project Atlas switched to DuckDB.",
        "Priya joined project Beacon.",
        "Project Beacon uses Redis.",
        "Project Beacon status is design.",
    ]),
    ("session-3", [
        "Project Atlas status is live.",
        "Miguel left project Atlas.",
        "Miguel joined project Beacon.",
        "Sara joined project Atlas.",
        "Sara lives in Oslo.",
    ]),
]


def events() -> list[tuple[int, str, str]]:
    """Yield (global sequence number, session id, sentence)."""
    out, seq = [], 0
    for session_id, sentences in SESSIONS:
        for s in sentences:
            out.append((seq, session_id, s))
            seq += 1
    return out
