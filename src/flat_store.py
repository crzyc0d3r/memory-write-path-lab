"""The write path most agent stacks bolt on at the end: append-only chunks.

Writes are cheap — raw text is appended, nothing is interpreted, updated,
or invalidated. The bill arrives at query time: retrieval can only rank
surface overlap, ties resolve to whatever was stored first, and superseded
facts remain forever as high-ranking chunks. The paper's phrase for what
this produces is "hallucinations of the past".
"""
from __future__ import annotations

import re
from dataclasses import dataclass


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


@dataclass
class StoredChunk:
    seq: int
    session: str
    text: str


class FlatStore:
    def __init__(self) -> None:
        self.chunks: list[StoredChunk] = []

    # -- write path: append, never interpret ------------------------------
    def write(self, session: str, text: str, seq: int) -> None:
        self.chunks.append(StoredChunk(seq=seq, session=session, text=text))

    # -- read path: rank by lexical overlap -------------------------------
    def query(self, question: str, k: int = 1) -> list[StoredChunk]:
        q = _words(question)
        ranked = sorted(
            self.chunks,
            key=lambda c: (-len(q & _words(c.text)), c.seq),  # ties -> oldest first
        )
        return ranked[:k]

    def answer(self, question: str) -> str:
        hits = self.query(question, k=1)
        return hits[0].text if hits else ""
