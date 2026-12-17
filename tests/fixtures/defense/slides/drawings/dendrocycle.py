"""A 39-node reservoir graph, scattered, then as a dendrocycle, then rewired so that no node is quiescent
(illustrative). Nodes are coloured by their class in the graph, edges by the class of their tail node."""

from types import SimpleNamespace

from deck.manim import esn as E
from sections.part1_transients.figures.common import *
from sections.part1_transients.figures.graph import ROLE_COL, classify, edge, node
from slides.drawings.nodes import direction

# ── graph: ring 0..9, dendrites 10..30, quiescent 31..38 ────────────────────────
RING = list(range(10))
DENDRITES = {  # nodes that hang from each ring node
    0: [10, 11, 12],
    1: [13],
    2: [14, 15, 16, 17],
    4: [18, 19],
    5: [20, 21, 22],
    6: [23],
    7: [24, 25, 26, 27, 28],
    8: [29, 30],
}
TILT = {0: 6, 1: -5, 2: 4, 3: -5, 4: -7, 5: 5, 6: -4, 7: 3, 8: -6}  # degrees off the radial direction
QUIESCENT_NODES = list(range(31, 39))
QUIESCENT_EDGES = [(31, 34), (32, 34), (32, 35), (33, 35), (34, 36), (35, 36), (35, 37), (33, 38)]
# rewired: three quiescent nodes in gaps of the ring, four at the tips of dendrites, one as a new dendrite
RING_REWIRED = [0, 1, 2, 3, 31, 4, 5, 6, 32, 7, 8, 33, 9]
DENDRITES_REWIRED = {a: chain + {1: [34], 4: [35], 6: [36], 8: [37]}.get(a, []) for a, chain in DENDRITES.items()} | {
    3: [38]
}
N = 39


def _edges(ring, dendrites):
    chains = [[a, *chain] for a, chain in dendrites.items()]
    return list(zip(ring, ring[1:] + ring[:1])) + [e for c in chains for e in zip(c, c[1:])]


EDGES = _edges(RING, DENDRITES) + QUIESCENT_EDGES
EDGES_REWIRED = _edges(RING_REWIRED, DENDRITES_REWIRED)


def _classes(edges):
    W = np.zeros((N, N))
    for j, i in edges:
        W[i, j] = 1
    return classify(W)


# ── layouts (slide px) ──────────────────────────────────────────────────────────
# which random point each node takes; chosen so that no edge passes over a node
# fmt: off
SCATTER_ORDER = [
    21, 28, 15, 38, 29, 12, 2, 23, 13, 1, 22, 37, 9, 19, 26, 34, 3, 17, 20, 6,
    7, 14, 32, 10, 30, 25, 31, 36, 35, 8, 16, 18, 5, 24, 27, 0, 11, 33, 4,
]
# fmt: on
RING_SPACING, CHAIN_SPACING = 75.0, 54.0
BLOCK_OFFSETS = [(-105, -85), (-105, 0), (-105, 85), (0, -42), (0, 42), (105, -42), (105, 42), (0, 118)]  # of the quiescent nodes


def _scattered(centre, scale):
    """Random points in the blob, one per node."""
    rng = np.random.default_rng(8)
    points = []
    while len(points) < N:
        p = E.BLOB_C + (rng.random(2) * 2 - 1) * E.BLOB_AB
        if E.inside(p) and all(np.hypot(*(p - q)) > 46 for q in points):
            points.append(p)
    points = (np.array(points) - E.BLOB_C) * scale + centre
    return dict(enumerate(points[SCATTER_ORDER]))


def _dendrocycle(ring, dendrites, centre):
    radius = RING_SPACING * len(ring) / (2 * np.pi)
    pos = {}
    for k, v in enumerate(ring):
        angle = 90 - 360 * k / len(ring)
        pos[v] = centre + radius * direction(angle)
        for m, w in enumerate(dendrites.get(v, []), start=1):
            pos[w] = pos[v] + m * CHAIN_SPACING * direction(angle + TILT[v])
    return pos


# ── drawing ─────────────────────────────────────────────────────────────────────
def _px(m):
    x, y, _ = m.get_center()
    return np.array([x * 100 + CX, CY - y * 100])


def _edge_color(tail, classes):
    return {"core": CORE, "downstream": DRIVEN, "quiescent": QUIESCENT}[classes[tail]]


def dendrocycle_graph(
    scattered_at=(960, 520), scattered_scale=1.4, ring_at=(735, 515), block_at=(1500, 525), rewired_at=(960, 515)
):
    """What is on the slide at first: blob, nodes, edges (scattered), block (outline around the quiescent nodes).
    to_dendrocycle, to_rewired: (node, where it goes) pairs. gone, stay: edges that disappear or not in the rewiring;
    cut: (ring edge, what is left of it) pairs; new_edges. leave, arrive: quiescent nodes in their old and new places.
    follow: for each_frame, edges stay attached to their nodes.
    Middles (px) of the three layouts: scattered_at; ring_at and block_at (dendrocycle and quiescent nodes); rewired_at."""
    scattered_at = np.array(scattered_at, float)
    SCATTERED = _scattered(scattered_at, scattered_scale)
    TIDY = _dendrocycle(RING, DENDRITES, np.array(ring_at, float))
    TIDY |= {v: np.array([block_at[0], block_at[1] - 20.0]) + o for v, o in zip(QUIESCENT_NODES, np.array(BLOCK_OFFSETS, float))}
    REWIRED = _dendrocycle(RING_REWIRED, DENDRITES_REWIRED, np.array(rewired_at, float))
    old, new = _classes(EDGES), _classes(EDGES_REWIRED)
    nodes = {v: node(SCATTERED[v], ROLE_COL[old[v]]) for v in range(N)}
    edges = {(a, b): edge(SCATTERED[a], SCATTERED[b], _edge_color(a, old)) for a, b in EDGES}

    def goes_to(places, which):
        return [(nodes[v], nodes[v].copy().move_to(P(*places[v]))) for v in which]

    def follow(group, progress):
        for (a, b), m in edges.items():
            if m in group.submobjects:
                m.become(edge(_px(nodes[a]), _px(nodes[b]), _edge_color(a, old)))

    def rewired(e):
        return edge(REWIRED[e[0]], REWIRED[e[1]], _edge_color(e[0], new))

    # a ring edge r -> r' with a node q inserted becomes r -> q
    cut = {e: next(f for f in EDGES_REWIRED if f[0] == e[0]) for e in _edges(RING, {}) if e not in EDGES_REWIRED}
    stay = [e for e in EDGES if e in EDGES_REWIRED or e in cut]
    fresh = [e for e in EDGES_REWIRED if e not in EDGES and e not in cut.values()]

    blob = E.blob().scale(scattered_scale, about_point=P(*E.BLOB_C)).shift(P(*scattered_at) - P(*E.BLOB_C))
    block = RoundedRectangle(
        corner_radius=U(22), width=U(330), height=U(320), stroke_color=QUIESCENT, stroke_width=1.6, fill_opacity=0
    )
    return SimpleNamespace(
        blob=blob,
        nodes=VGroup(*nodes.values()),
        edges=VGroup(*edges.values()),
        block=block.move_to(P(*block_at)),
        to_dendrocycle=goes_to(TIDY, range(N)),
        to_rewired=goes_to(REWIRED, [v for v in range(N) if v not in QUIESCENT_NODES]),
        gone=VGroup(*[edges[e] for e in EDGES if e not in stay]),
        stay=VGroup(*[edges[e] for e in stay]),
        cut=[(edges[e], rewired(f)) for e, f in cut.items()],
        new_edges=VGroup(*[rewired(e) for e in fresh]),
        leave=[nodes[v] for v in QUIESCENT_NODES],
        arrive=[node(REWIRED[v], ROLE_COL[new[v]]) for v in QUIESCENT_NODES],
        follow=follow,
    )


# ── bar of the class fractions ──────────────────────────────────────────────────
def _bar(edges, at, width, height):
    classes = list(_classes(edges).values())
    segments, middles, x = VGroup(), [], at[0]
    for role in ("core", "downstream", "quiescent"):
        w = width * classes.count(role) / N
        r = Rectangle(width=U(max(w, 0.01)), height=U(height), fill_color=ROLE_COL[role], fill_opacity=1, stroke_width=0)
        segments.add(r.move_to(P(x + w / 2, at[1])))
        middles.append(x + w / 2)
        x += w
    return SimpleNamespace(segments=segments, middles=middles, right=at[0] + width, y=at[1])


def class_bars(at=(560, 900), width=800, height=28):
    """Before and after the rewiring: segments (core, driven, quiescent) and their middles (x). at: middle of the left end."""
    return _bar(EDGES, at, width, height), _bar(EDGES_REWIRED, at, width, height)
