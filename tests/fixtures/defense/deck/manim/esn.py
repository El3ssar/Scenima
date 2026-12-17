"""The ESN drawing of the Motivation chain (blob, recurrent network, input and output nodes), placed anywhere: used by
the Motivation and Part 1 clips (esn_drawing, res_node, ...) and by Part 4 (rounded_path, tri_tip).

The geometry and the wiring are those of one fixed small network: 30 nodes sampled in a blob, W_0 entries U[-1, 1] on
the drawn edges rescaled to spectral radius RHO_DEMO, W_in entries U[-1, 1] on the drawn input edges. Coordinates are
slide px of the full-size Motivation layout.
"""
from __future__ import annotations

from deck.manim.base import *  # noqa: F401,F403

# ── colours ──────────────────────────────────────────────────────────────────
EDGE_REC = MUTED
EDGE_IN = "#5C6B7A"
BLOB_FILL = "#EEF3F9"
BLOB_LINE = "#B4C6DC"

# ── geometry ─────────────────────────────────────────────────────────────────
X_IN, X_OUT = 330.0, 1590.0
IO_Y = np.array([520.0, 630.0, 740.0])
R_IO, R_RES = 26.0, 14.0
BLOB_C = np.array([960.0, 615.0])
BLOB_AB = np.array([300.0, 215.0])
LOOP_Y, BUS_L, BUS_R = 290.0, 230.0, 1670.0
RHO_DEMO = 0.9
SEED_GEOM, SEED_W = 7, 11
A5 = np.array([BUS_L, LOOP_Y])          # anchor of the drawing


def blob_radius(th):
    return 1 + 0.045 * np.sin(3 * th + 0.6) + 0.03 * np.cos(5 * th + 1.1) + 0.02 * np.sin(7 * th)


def blob_pts(n=240):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = blob_radius(th)
    return np.column_stack([BLOB_C[0] + BLOB_AB[0] * r * np.cos(th), BLOB_C[1] + BLOB_AB[1] * r * np.sin(th)])


def inside(p, margin=0.85):
    d = (p - BLOB_C) / BLOB_AB
    return np.hypot(*d) < margin * blob_radius(np.arctan2(d[1], d[0]))


def sample_nodes(n=30, dmin=60.0):
    rng = np.random.default_rng(SEED_GEOM)
    pts = []
    for _ in range(50000):
        if len(pts) == n:
            break
        p = BLOB_C + (rng.random(2) * 2 - 1) * BLOB_AB
        if inside(p) and all(np.hypot(*(p - q)) > dmin for q in pts):
            pts.append(p)
    assert len(pts) == n
    return np.array(pts)


NODES = sample_nodes()
N = len(NODES)


def wiring():
    rng = np.random.default_rng(SEED_W)
    D = np.linalg.norm(NODES[:, None] - NODES[None], axis=2)
    edges = []                                   # (j -> i): W_ij != 0, node i listens to node j
    for j in range(N):
        nn = np.argsort(D[j])[1:5]
        for i in rng.choice(nn, size=rng.integers(1, 3), replace=False):
            if (j, int(i)) not in edges and (int(i), j) not in edges:
                edges.append((j, int(i)))
    for _ in range(6):
        j, i = (int(v) for v in rng.choice(N, 2, replace=False))
        if 150 < D[i, j] < 330 and (j, i) not in edges and (i, j) not in edges:
            edges.append((j, i))
    W0 = np.zeros((N, N))
    for j, i in edges:
        W0[i, j] = rng.uniform(-1, 1)
    rho0 = max(abs(np.linalg.eigvals(W0)))
    W = RHO_DEMO * W0 / rho0
    left = np.where(NODES[:, 0] < BLOB_C[0] - 20)[0]
    Win = np.zeros((N, 3))
    in_edges = []
    for k in range(3):
        cand = left[np.argsort(np.abs(NODES[left, 1] - IO_Y[k]) + 0.4 * NODES[left, 0])][:7]
        for t in rng.choice(cand, size=4, replace=False):
            Win[t, k] = rng.uniform(-1, 1)
            in_edges.append((k, int(t)))
    return W0, W, Win, edges, in_edges


W0, WMAT, WIN, EDGES, IN_EDGES = wiring()
READ_NODES = [int(i) for i in np.argsort(-NODES[:, 0])[:7]]


def node_color(a):
    a = float(np.clip(a, 0, 1))
    return interpolate_color(ManimColor(PALE), ManimColor(INTRO), 0.18 + 0.82 * a ** 0.8) if a > 0 else ManimColor(PALE)


def act_level(x):
    return np.clip(np.abs(x) / 0.85, 0, 1)


# ── mobjects ─────────────────────────────────────────────────────────────────
def shrink_ends(p, q, ra, rb):
    u = (q - p) / np.linalg.norm(q - p)
    return p + u * ra, q - u * rb


def rec_edge(j, i, tip=False, color=EDGE_REC, width=1.7):
    p, q = shrink_ends(NODES[j], NODES[i], R_RES + 3, R_RES + (5 if tip else 3))
    e = ArcBetweenPoints(P(*p), P(*q), angle=-0.42, stroke_color=color, stroke_width=width)
    if tip:
        e.add_tip(tip_length=U(17), tip_width=U(13))
        e.get_tip().set_fill(color, 1).set_stroke(width=0)
    return e


def in_edge(k, i, color=EDGE_IN, width=2.0):
    p, q = shrink_ends(np.array([X_IN, IO_Y[k]]), NODES[i], R_IO + 2, R_RES + 3)
    return Line(P(*p), P(*q), stroke_color=color, stroke_width=width)


def out_edge(src, k, r_src):
    p, q = shrink_ends(np.asarray(src, float), np.array([X_OUT, IO_Y[k]]), r_src, R_IO + 2)
    return Line(P(*p), P(*q), stroke_color=ORANGE, stroke_width=2.3, stroke_opacity=0.8)


def io_node(k, x, color):
    return Circle(radius=U(R_IO), fill_color=color, fill_opacity=1, stroke_color=WHITE,
                  stroke_width=2.5).move_to(P(x, IO_Y[k]))


def blob():
    pts = blob_pts()
    b = VMobject(fill_color=BLOB_FILL, fill_opacity=1, stroke_color=BLOB_LINE, stroke_width=2.2)
    b.set_points_smoothly([P(*p) for p in np.vstack([pts, pts[:1]])])
    return b


def res_node(i, a):
    return Circle(radius=U(R_RES), fill_color=node_color(a), fill_opacity=1, stroke_color=WHITE,
                  stroke_width=2.0).move_to(P(*NODES[i]))


def rounded_path(points, r=24.0):
    pts = [np.asarray(p, float) for p in points]
    v = VMobject()
    v.start_new_path(P(*pts[0]))
    for a, b, c in zip(pts[:-2], pts[1:-1], pts[2:]):
        u1 = (a - b) / np.linalg.norm(a - b)
        u2 = (c - b) / np.linalg.norm(c - b)
        v.add_line_to(P(*(b + u1 * r)))
        v.add_quadratic_bezier_curve_to(P(*b), P(*(b + u2 * r)))
    v.add_line_to(P(*pts[-1]))
    return v


def tri_tip(x, y, size=12.0, color=ORANGE):
    return Polygon(P(x, y), P(x - size, y - 0.55 * size), P(x - size, y + 0.55 * size),
                   fill_color=color, fill_opacity=1, stroke_color=color, stroke_width=0)


def esn_drawing(scale, anchor, with_readout=False, levels=None, stroke=None):
    """The Motivation ESN diagram (blob, recurrent edges, input edges, nodes, input nodes [, readout]) scaled by
    `scale` about the M5 anchor and moved so that the M5 anchor lands at slide px `anchor`.
    Returns dict of VGroups: blob, rec, ins, nodes, inp, (ro, outp). Node shading from `levels` (0..1, len N)."""
    lv = np.zeros(N) if levels is None else np.asarray(levels)
    d = dict(blob=blob(), rec=VGroup(*[rec_edge(j, i) for j, i in EDGES]),
             ins=VGroup(*[in_edge(k, i) for k, i in IN_EDGES]),
             nodes=VGroup(*[res_node(i, lv[i]) for i in range(N)]),
             inp=VGroup(*[io_node(k, X_IN, INK) for k in range(3)]))
    if with_readout:
        d["ro"] = VGroup(*[out_edge(NODES[i], k, R_RES + 2) for i in READ_NODES for k in range(3)])
        d["outp"] = VGroup(*[io_node(k, X_OUT, ORANGE) for k in range(3)])
    z = dict(blob=0, rec=1.2, ins=1.1, ro=1.0, nodes=3, inp=4, outp=4)
    f = stroke if stroke is not None else max(0.5, scale ** 0.5)
    for k, m in d.items():
        m.set_z_index(z[k])
        m.scale(scale, about_point=P(*A5))
        m.shift(P(*anchor) - P(*A5))
        for s in m.get_family():
            if s.get_stroke_width() > 0:
                s.set_stroke(width=s.get_stroke_width() * f, family=False)
    return d


def set_levels(nodes, levels):
    for nd, a in zip(nodes, levels):
        nd.set_fill(node_color(float(a)), 1)
