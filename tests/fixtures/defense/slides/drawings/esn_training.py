"""Teacher forcing, ridge readout and closed loop of the drawn echo state network: the plot of u(t) under the network
and the rows of Z and D on the right. Every unit is min-max scaled over the drawn window (illustrative shading)."""

from functools import lru_cache
from types import SimpleNamespace

from deck.manim.esn import *
from sections.motivation.figures.common import lorenz

STEPS, WASHOUT, LOOP = 90, 25, 58  # drawn steps, end of the drawn washout, end of the drawn training (the loop closes)
CELL, GAP, HEIGHT = 15.0, 2.0, 30.0  # the matrices
COLUMNS = [int(i) for i in np.argsort(NODES[:, 0])]  # columns of Z: nodes from left to right


@lru_cache
def _forecast():
    """The closed-loop forecast drawn after the training: a 500-node ESN (readout on [x, x^2, 1], as deck.lorenz_esn)
    trained on the same standardised Lorenz on its 0.02 grid, teacher-forced up to drawn step LOOP, then fed back;
    every second point is kept, like u(t). The drawn 30-node network is too small to forecast."""
    u = lorenz(320)  # 0.02 grid; the drawn u(t) is u[::2]
    rng = np.random.default_rng(0)
    M = 500
    A = (rng.random((M, M)) < 6 / M) * rng.uniform(-1, 1, (M, M))
    W = A * 0.9 / np.max(np.abs(np.linalg.eigvals(A)))
    W_in, b = rng.uniform(-0.15, 0.15, (M, 3)), rng.uniform(-0.2, 0.2, M)
    step = lambda x, v: np.tanh(W @ x + W_in @ v + b)
    feat = lambda x: np.concatenate([x, x**2, [1.0]])
    start, train = 2 * LOOP, (1000, 14000)  # forecast from the 0.02 index of drawn step LOOP; training stretch
    x, F = np.zeros(M), []
    for n in range(train[0] - 500, train[1]):
        x = step(x, u[n])
        if n >= train[0]:
            F.append(feat(x))
    F = np.array(F)
    W_out = np.linalg.solve(F.T @ F + 1e-6 * np.eye(F.shape[1]), F.T @ u[train[0] + 1 : train[1] + 1])
    x = np.zeros(M)  # no data before the window: the warm-up starts at its first point
    for n in range(start):
        x = step(x, u[n])
    y, out = feat(x) @ W_out, []
    for _ in range(2 * (STEPS - LOOP)):
        out.append(y)
        x = step(x, y)
        y = feat(x) @ W_out
    return np.array(out)[::2]  # out[k] is drawn step LOOP + k


@lru_cache
def _run():
    """u(t): Lorenz every 0.04, standardised. x(n) = (1-a) x(n-1) + a tanh(s W_in u(n) + W x(n-1)) from x = 0; ridge
    fit of u(n+1); two closed-loop steps."""
    T0, T, beta, a, s = 100, 2500, 1e-6, 0.35, 0.4
    step = lambda x, u: (1 - a) * x + a * np.tanh(s * WIN @ u + WMAT @ x)
    u = lorenz(320)[::2]
    X, x = np.zeros((T, N)), np.zeros(N)
    for n in range(T):
        X[n] = x = step(x, u[n])
    Z, D = X[T0:T], u[T0 + 1 : T + 1]
    W_out = D.T @ Z @ np.linalg.inv(Z.T @ Z + beta * np.eye(N))
    closed = []
    for _ in range(2):
        x = step(x, W_out @ x)
        closed.append(act_level(x))
    X = X[:STEPS]
    levels = np.clip((X - X.min(0)) / np.maximum(X.max(0) - X.min(0), 1e-9), 0, 1)
    return u, levels, closed


def _input_color(u):
    a = float(np.clip(abs(u) / 2, 0, 1))
    return interpolate_color(ManimColor("#DDE2EA"), ManimColor(INK), 0.15 + 0.85 * a**0.8)


def esn_training(
    plot_x=(150, 700), plot_y=(625, 915), middle_y=755, amplitude=44, Z_x=1100, D_x=1590, first_row=335, row_step=68
):
    """plot_x, plot_y: sides of the plot; middle_y, amplitude: height of the zero of u(t), px of one standard deviation;
    Z_x, D_x: left sides of the matrices; first_row, row_step: height of their first row, distance between rows.
    plot (axes, washout, training, data), fit (closed-loop forecast after the training), Z and D (rows, brackets); washout_x, train_x: their middles;
    row_y(k): height of row k; last: node levels at the end of the drawn window, closed: those of the two closed-loop steps."""
    (x_left, x_right), (top, axis_y) = plot_x, plot_y

    def x_of(n):
        return x_left + (x_right - x_left) * n / (STEPS - 1)

    def curve(v, start, end, color, width, shift=0):
        pts = [P(x_of(n + shift), middle_y - amplitude * float(v[n])) for n in range(start, end + 1)]
        return VMobject().set_points_smoothly(pts).set_stroke(color, width).set_fill(opacity=0)

    def row_y(k):
        return first_row + row_step * k

    def cells(x0, k, colors):
        return VGroup(
            *[
                Rectangle(width=U(CELL - GAP), height=U(HEIGHT), fill_color=c, fill_opacity=1, stroke_width=0).move_to(
                    P(x0 + i * CELL + (CELL - GAP) / 2, row_y(k))
                )
                for i, c in enumerate(colors)
            ]
        ).set_z_index(2)

    def brackets(x0, columns):
        a, b, y0, y1 = x0 - 8, x0 + columns * CELL - GAP + 8, row_y(0) - HEIGHT / 2 - 6, row_y(4) + 26
        left = VMobject().set_points_as_corners([P(a + 7, y0), P(a, y0), P(a, y1), P(a + 7, y1)])
        right = VMobject().set_points_as_corners([P(b - 7, y0), P(b, y0), P(b, y1), P(b - 7, y1)])
        return VGroup(left, right).set_stroke(MUTED, 2.0).set_z_index(2)

    u, levels, closed = _run()
    y = _forecast()
    axis = Arrow(
        P(x_left, axis_y),
        P(x_right + 30, axis_y),
        buff=0,
        stroke_color=MUTED,
        stroke_width=2.0,
        tip_length=U(12),
        max_tip_length_to_length_ratio=1,
    ).set_z_index(0.5)
    zero = Line(P(x_left, middle_y), P(x_right, middle_y), stroke_color=LIGHT, stroke_width=1.2).set_z_index(0.5)
    washout = Rectangle(
        width=U(x_of(WASHOUT) - x_left), height=U(axis_y - top), fill_color="#F0F2F6", fill_opacity=1, stroke_width=0
    )
    washout.move_to(P((x_left + x_of(WASHOUT)) / 2, (top + axis_y) / 2)).set_z_index(0.2)
    training = Rectangle(
        width=U(x_of(LOOP) - x_of(WASHOUT)), height=U(axis_y - top), fill_color="#E6EDF6", fill_opacity=1, stroke_width=0
    )
    training.move_to(P((x_of(WASHOUT) + x_of(LOOP)) / 2, (top + axis_y) / 2)).set_z_index(0.2)
    data = VGroup(
        curve(u[:, 0], 0, WASHOUT, LIGHT, 3.0).set_z_index(1.95),
        curve(u[:, 0], WASHOUT, STEPS - 1, INK, 3.0).set_z_index(2),
    )
    Z = [cells(Z_x, k, [node_color(levels[WASHOUT + k, i]) for i in COLUMNS]) for k in range(4)]
    D = [cells(D_x, k, [_input_color(v) for v in u[WASHOUT + k + 1]]) for k in range(4)]
    return SimpleNamespace(
        plot=VGroup(axis, zero, washout, training, data),
        fit=curve(y[:, 0], 0, STEPS - LOOP - 1, ORANGE, 3.4, shift=LOOP).set_z_index(2.2),
        Z=SimpleNamespace(rows=VGroup(*Z), brackets=brackets(Z_x, N)),
        D=SimpleNamespace(rows=VGroup(*D), brackets=brackets(D_x, 3)),
        row_y=row_y,
        washout_x=(x_left + x_of(WASHOUT)) / 2,
        train_x=(x_of(WASHOUT) + x_of(LOOP)) / 2,
        last=levels[-1],
        closed=closed,
    )
