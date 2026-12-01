"""Laptop-scale graph generator and plaintext BFS oracle (verification only)."""
from __future__ import annotations

import random

import networkx as nx
import numpy as np


def generate_graph_table(
    elements: int,
    max_degree: int = 32,
    seed: int = 1,
    source: int = 0,
) -> tuple[np.ndarray, nx.DiGraph]:
    """Create the paper-style combined node/edge table (20% node rows).

    Records are uint32 triples (src, dst, value). The directed graph has no
    self-loops or parallel edges. A node is represented as (u,u,value).
    """
    if elements < 5:
        raise ValueError("elements must be at least five")
    nodes = elements // 5
    edges = elements - nodes
    if nodes < 2:
        raise ValueError("at least two node rows are required")
    degree = min(max_degree, nodes - 1)
    if degree < 1 or edges > nodes * degree:
        raise ValueError(f"{edges} edge rows exceed {nodes} nodes * degree {degree}")
    if not 0 <= source < nodes:
        raise ValueError("source node is out of range")

    rng = random.Random(seed)
    # Spread the edge budget evenly across node IDs before shuffling so the
    # generated degree profile is not concentrated on the first few vertices.
    sources = [index % nodes for index in range(edges)]
    rng.shuffle(sources)
    outgoing: list[set[int]] = [set() for _ in range(nodes)]
    edge_rows: list[tuple[int, int, int]] = []
    for u in sources:
        if len(outgoing[u]) >= degree:
            raise RuntimeError("source scheduling exceeded maximum degree")
        while True:
            v = rng.randrange(nodes - 1)
            if v >= u:
                v += 1
            if v not in outgoing[u]:
                outgoing[u].add(v)
                edge_rows.append((u, v, 0))
                break

    table = np.zeros((elements, 3), dtype=np.uint32)
    for u in range(nodes):
        table[u] = (u, u, int(u == source))
    table[nodes:] = np.asarray(edge_rows, dtype=np.uint32)
    # Shuffle every tuple together so no input order encodes node/edge blocks.
    order = list(range(elements))
    rng.shuffle(order)
    table = table[order].copy()

    graph = nx.DiGraph()
    graph.add_nodes_from(range(nodes))
    graph.add_edges_from((u, v) for u, v, _ in edge_rows)
    return table, graph


def plaintext_bfs(graph: nx.DiGraph, source: int, iterations: int = 4) -> dict[int, int]:
    """Plaintext oracle only; it is never called by a party process."""
    distances = {source: 0}
    frontier = {source}
    for depth in range(1, iterations + 1):
        next_frontier: set[int] = set()
        for u in frontier:
            next_frontier.update(graph.successors(u))
        next_frontier -= distances.keys()
        distances.update({v: depth for v in next_frontier})
        frontier = next_frontier
    return distances
