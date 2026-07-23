# memory-write-path-lab

A runnable demonstration that an agent memory system's reliability is decided at **write time**, not query time.

Agent-native memory — memory built for an agent that keeps running — has to hold facts across sessions, update them when they change, drop the stale ones, and hand back the right piece on demand. That makes it a real data system, not a pile of saved chunks. Recent evaluation work that decomposes memory systems into four stages (representation, extraction, retrieval, maintenance) keeps finding the same thing: the systems that stay correct under fact updates and cross-session reasoning are the ones that add structure *as memory is written*. Flat stores fail the same way every time — superseded facts keep ranking well and come back as answers. This lab reproduces that result in a few hundred lines: one event stream, two write paths, ten questions.

Paper that motivated the comparison: [arxiv.org/pdf/2606.24775](https://arxiv.org/pdf/2606.24775). A production-grade open-source system built on the same write-time-structure principle (typed entities and edges defined as a Pydantic ontology, temporal edge invalidation): [getzep/graphiti](https://github.com/getzep/graphiti).

## The two write paths

**FlatStore** appends raw sentence chunks. Writes are free; nothing is interpreted, updated, or invalidated. Retrieval ranks lexical overlap, and ties resolve to the oldest chunk.

**GraphStore** validates every write against a Pydantic ontology — entity types (`Person`, `Project`, `Tool`, `City`, `Status`), relation types (`WORKS_ON`, `USES`, `LIVES_IN`, `HAS_STATUS`), and source/target constraints. Functional relations upsert: a new value closes the superseded edge with a `valid_to` timestamp instead of piling up beside it. Maintenance is local — an update touches exactly the edges it supersedes.

Both stores ingest the *same* sentences through the *same* extraction budget (deterministic pattern rules standing in for an LLM extractor, so runs are reproducible).

## What a run shows

```
$ python bench.py
typed graph store : 10/10
flat chunk store  : 2/10   (stale answers: 3)
```

The flat store's three stale answers are the paper's "hallucinations of the past": *Dana lives in Berlin* (she moved to Lisbon), *Atlas status is planning* (it went live), *Atlas uses Postgres* (it switched to DuckDB). Its two correct answers are facts that never changed — append-only storage works fine until reality updates. The multi-hop questions (which cities are home to Atlas members; who works on a project that uses Redis) have no single chunk to find, so the flat store cannot answer them even in principle, while the graph store resolves them as edge joins.

Two structural takeaways the code makes concrete. A distinction the extractor never makes cannot be recovered by any later query — entity types are assigned in `extractor.py` by the grammatical role a name plays, and every downstream filter depends on that write-time decision. And upkeep must stay local — `GraphStore.write` closes exactly the superseded edge, never rewrites the store; `bench.py --dump-graph` prints the full audit trail of validity windows.

## Code map

| Path | Stage | Responsibility |
|---|---|---|
| `src/schemas.py` | 1 representation | Pydantic ontology: entity/relation types, source→target constraints, functional relations, bitemporal-lite `Fact` |
| `src/extractor.py` | 2 extraction | deterministic sentence → typed-fact rules; where structure is decided |
| `src/flat_store.py` | — | the bolt-on baseline: append-only chunks + overlap ranking |
| `src/graph_store.py` | 3 retrieval + 4 maintenance | validated writes, local upsert/invalidation, typed queries, history queries, multi-hop joins |
| `src/stream.py` | — | three-session scripted conversation stream with fact updates |
| `bench.py` | — | ingests the stream into both stores, runs the ten queries, prints the scorecard |
| `tests/test_bench.py` | — | locks the scorecard; proves ill-typed writes are rejected and upserts stay local |

## Architecture

```mermaid
flowchart LR
    E[three-session<br/>event stream] --> X[extractor<br/>write-time typing]
    E -->|raw text| F[FlatStore<br/>append-only chunks]
    X -->|typed, validated facts| G[GraphStore<br/>ontology + validity windows]
    Q[ten queries:<br/>current facts, updates,<br/>multi-hop joins] --> F
    Q --> G
    F --> S[scorecard]
    G --> S
    S -->|stale answers vs<br/>local invalidation| T[takeaway: structure<br/>lives at write time]
```

## Run it

```bash
pip install -r requirements.txt
python bench.py               # scorecard
python bench.py --dump-graph  # + every edge with its validity window
python -m pytest tests/ -q
```

Python 3.10+; the only runtime dependency is `pydantic`.
