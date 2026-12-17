"""Small dendrocycle with a separate quiescent tree, nodes coloured by class (illustrative)."""

from types import SimpleNamespace

from deck.manim.base import CORE, DRIVEN, QUIESCENT, VGroup, np
from slides.drawings.nodes import direction, edge, node

CENTRE = np.array([600.0, 540.0])
N_RING, R_RING = 8, 112.0
R_NODE = 16.0
SPACING = 58.0  # between the nodes of a chain
CHAINS = {0: (2, 6), 1: (1, -5), 2: (3, 4), 4: (2, -6), 5: (3, 5), 6: (1, -4), 7: (2, 5)}  # ring node: length, tilt
TREE = [(828, 700), (910, 668), (872, 782), (994, 700)]
TREE_EDGES = [(0, 1), (0, 2), (1, 3)]


def _node(p, color):
    return node(p, color, R_NODE, border=2.0)


def _edge(p, q, color):
    return edge(p, q, color, gap=R_NODE + 3, width=2.4, tip=11, half_tip=4.5, overlap=1)


def node_classes():
    """core_nodes, core_edges; driven: one (edge, node) per step of the chains; quiescent; chain_end: last node of the
    longest chain on the right."""
    angles = [90.0 - 360.0 * k / N_RING for k in range(N_RING)]
    ring = [CENTRE + R_RING * direction(a) for a in angles]

    driven, ends = VGroup(), {}
    for k, (length, tilt) in CHAINS.items():
        u = direction(angles[k] + tilt)
        chain = [ring[k] + m * SPACING * u for m in range(length + 1)]
        for m in range(length):
            driven.add(VGroup(_edge(chain[m], chain[m + 1], CORE if m == 0 else DRIVEN), _node(chain[m + 1], DRIVEN)))
        ends[k] = driven[-1][1]

    return SimpleNamespace(
        core_nodes=VGroup(*[_node(p, CORE) for p in ring]),
        core_edges=VGroup(*[_edge(ring[k], ring[(k + 1) % N_RING], CORE) for k in range(N_RING)]),
        driven=driven,
        quiescent=VGroup(
            *[_edge(TREE[i], TREE[j], QUIESCENT) for i, j in TREE_EDGES], *[_node(p, QUIESCENT) for p in TREE]
        ),
        chain_end=ends[2],
    )
