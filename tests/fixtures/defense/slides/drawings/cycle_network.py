"""Illustrative, hand-made network of 24 nodes: 7 core nodes on a directed cycle (the ring), 10 driven nodes in short
chains leaving it, 7 quiescent nodes (a tree feeding the ring and a chain feeding a driven node)."""

from types import SimpleNamespace

from deck.manim.base import CITE, VGroup, np
from sections.part1_transients.figures.graph import edge, node
from slides.drawings.nodes import direction

CORE = [f"c{k}" for k in range(7)]
PARENT = {  # of the driven nodes; parents come first
    "d0a": "c0",
    "d0b": "d0a",
    "d2a": "c2",
    "d2b": "d2a",
    "d2c": "d2b",
    "d2d": "d2b",
    "d3a": "c3",
    "d4a": "c4",
    "d4b": "d4a",
    "d1a": "c1",
}
DRIVEN = list(PARENT)
QUIESCENT = ["qa", "qb", "qc", "qd", "qe", "qf", "qg"]
ROLES = {"core": CORE, "driven": DRIVEN, "quiescent": QUIESCENT}
# (tail, head)
RING = list(zip(CORE, CORE[1:] + CORE[:1]))
CHAINS = [(parent, v) for v, parent in PARENT.items()]
TREE = [("qa", "qc"), ("qb", "qc"), ("qc", "qd"), ("qe", "qd"), ("qd", "c5"), ("qg", "qf"), ("qf", "d4a")]
EDGES = RING + CHAINS + TREE

RADIUS, GAP = 110.0, 64.0


def _layout(centre, scale):
    """node -> (x, y) px"""
    angle = {v: 90 - 360 * k / len(CORE) for k, v in enumerate(CORE)}
    pos = {v: RADIUS * direction(angle[v]) for v in CORE}

    def outwards(anchor, turn, *chain):
        for m, v in enumerate(chain, 1):
            pos[v] = pos[anchor] + m * GAP * direction(angle[anchor] + turn)

    outwards("c0", 0, "d0a", "d0b")
    outwards("c1", 0, "d1a")
    outwards("c2", 4, "d2a", "d2b")
    outwards("c3", -4, "d3a")
    outwards("c4", 0, "d4a", "d4b")
    for v, turn in (("d2c", 32), ("d2d", -32)):
        pos[v] = pos["d2b"] + GAP * direction(angle["c2"] + 4 + turn)
    for v, head, shift in (
        ("qd", "c5", (-82, 0)),
        ("qc", "qd", (-72, -48)),
        ("qe", "qd", (-72, 48)),
        ("qa", "qc", (-76, -40)),
        ("qb", "qc", (-76, 34)),
        ("qf", "d4a", (-80, 0)),
        ("qg", "qf", (-76, 0)),
    ):
        pos[v] = pos[head] + np.array(shift)
    return {v: np.array(centre, float) + scale * p for v, p in pos.items()}


def cycle_network(at=(975, 628), scale=1.42):
    """nodes and edges by role (an edge has the role of its tail). at: middle of the ring; scale: of the distances (the
    nodes keep their size)."""
    pos = _layout(at, scale)
    nodes = {role: VGroup(*[node(pos[v], CITE) for v in members]) for role, members in ROLES.items()}
    edges = {role: VGroup(*[edge(pos[a], pos[b]) for a, b in EDGES if a in members]) for role, members in ROLES.items()}
    return SimpleNamespace(nodes=nodes, edges=edges, all=VGroup(*edges.values(), *nodes.values()))
