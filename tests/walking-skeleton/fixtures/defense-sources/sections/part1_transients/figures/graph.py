"""Node roles of a reservoir graph and how its nodes and links are drawn.

Signal convention: arrow j -> i iff W[i, j] != 0.
"""
from __future__ import annotations

import networkx as nx

from deck.manim import esn as E
from sections.part1_transients.figures.common import *  # noqa: F401,F403

R_N = 14.0                       # node radius (slide px)
Q_TXT = "#6E7787"                # text colour of the quiescent class (QUIESCENT is too light for text)
ROLE_COL = dict(core=CORE, downstream=DRIVEN, quiescent=QUIESCENT)


def classify(W) -> dict:
    """core = on a directed cycle (non-trivial SCC or self-loop); downstream (the driven nodes) = reachable from a core
    node; quiescent = everything else (no cycle upstream)."""
    G = nx.DiGraph()
    G.add_nodes_from(range(W.shape[0]))
    G.add_edges_from((int(j), int(i)) for i, j in zip(*np.nonzero(W)))
    core = set()
    for comp in nx.strongly_connected_components(G):
        if len(comp) > 1 or any(G.has_edge(v, v) for v in comp):
            core |= comp
    down = set()
    for c in core:
        down |= nx.descendants(G, c)
    down -= core
    return {v: "core" if v in core else "downstream" if v in down else "quiescent" for v in G.nodes}


def node(p, col):
    return Circle(radius=U(R_N), fill_color=col, fill_opacity=1, stroke_color=WHITE,
                  stroke_width=2.2).move_to(P(*p)).set_z_index(3)


def edge(p, q, color=E.EDGE_REC, width=2.0):
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = (q - p) / np.linalg.norm(q - p)
    a, b = p + u * (R_N + 3), q - u * (R_N + 3)
    tl, tw = 13.0, 10.0
    c = b - u * tl
    n = np.array([-u[1], u[0]])
    line = Line(P(*a), P(*(c + u * 1.0)), stroke_color=color, stroke_width=width)
    tip = Polygon(P(*b), P(*(c + n * tw / 2)), P(*(c - n * tw / 2)), fill_color=color, fill_opacity=1,
                  stroke_width=0)
    return VGroup(line, tip).set_z_index(1)
