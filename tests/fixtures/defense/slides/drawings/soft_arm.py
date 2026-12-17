"""Physical reservoir: a soft silicone arm in a water tank, its base rotated by a motor (input), bend sensors along it
(state, shade = |bend|), after Nakajima et al. 2015 (Sci. Rep. 5:10487). 8 s loop.

Planar chain of N_LINKS rigid links (absolute angles psi from the vertical), linearised kinematics: bending energy
EI ~ r^4, mass m ~ r^2 (silicone + added water mass), water drag c1 v + c2 |v| v ~ r, radius tapering to TAPER. The motor
command A sin(p) sin(2p) sin(4p) is the product of sines of the paper, periodic in the loop; the arm is driven from rest
for N_PERIODS periods and the last one is shown. Arbitrary units (arm length 1); the drawn angles are exact."""

from functools import cache
from types import SimpleNamespace

from scipy.integrate import solve_ivp

from deck.manim import esn as E
from deck.manim.base import *
from deck.stage import redrawn

FPS, N_FRAMES, PERIOD = 30, 240, 8.0

# simulation
N_LINKS, N_PERIODS, N_SENSORS = 24, 10, 10
TAPER, BENDING, DRAG_1, DRAG_2, AMPLITUDE = 0.4, 0.06, 0.6, 4.0, np.radians(40)

# drawing: px from the top left corner of the 540 x 400 panel
TANK_X0, TANK_X1, TANK_Y0, TANK_Y1, WATER_Y = 80.0, 410.0, 44.0, 378.0, 70.0
BASE, LENGTH, HALF_WIDTH = np.array([245.0, 52.0]), 300.0, 12.0
U_END, MOTOR_Y = (144.0, 26.0), 26
NODE, NODE_R = np.array([486.0, 200.0]), 17.0
WATER, TANK_LINE, ARM, ARM_LINE = "#E3EAF3", "#9AA3B2", "#8DA9C9", "#7F9CC0"


# ── simulation ───────────────────────────────────────────────────────────────
def _raw(t):
    p = 2 * np.pi * np.asarray(t) / PERIOD
    return np.sin(p) * np.sin(2 * p) * np.sin(4 * p)


RAW_MAX = float(np.abs(_raw(np.linspace(0, PERIOD, 40001))).max())


def _motor(t):
    return AMPLITUDE * _raw(t) / RAW_MAX


@cache
def _simulate():
    n, h = N_LINKS, 1.0 / N_LINKS
    radius = lambda s: 1.0 - (1.0 - TAPER) * s
    s = np.arange(1, n + 1) * h
    mass = radius(s) ** 2 * h
    EI = BENDING * radius(np.arange(n) * h) ** 4
    c1, c2 = DRAG_1 * radius(s) * h, DRAG_2 * radius(s) * h
    T = np.tril(np.ones((n, n)))
    M_inv = np.linalg.inv(h * h * T.T @ np.diag(mass) @ T)
    D = np.eye(n) - np.eye(n, k=-1)
    K = D.T @ np.diag(EI / h) @ D

    def rhs(t, y):
        psi, omega = y[:n], y[n:]
        v = h * T @ omega
        torque = -K @ psi + h * T.T @ (-c1 * v - c2 * np.abs(v) * v)
        torque[0] += EI[0] / h * _motor(t)
        return np.concatenate([omega, M_inv @ torque])

    times = np.arange(N_PERIODS * N_FRAMES + 1) / FPS
    sol = solve_ivp(rhs, (0, times[-1]), np.zeros(2 * n), t_eval=times, method="LSODA", rtol=1e-9, atol=1e-11)
    psi = sol.y.T[-N_FRAMES - 1 : -1, :n]
    theta = _motor(np.arange(N_FRAMES) / FPS)
    bend = np.diff(np.column_stack([theta, psi]), axis=1) / h
    joints = np.clip(np.round(np.linspace(0.08, 0.92, N_SENSORS) * n).astype(int), 1, n - 1)
    sensors = bend[:, joints]
    full_shade = float(np.percentile(np.abs(sensors), 97))
    return SimpleNamespace(psi=psi, theta=theta, joints=joints, shade=np.minimum(np.abs(sensors) / full_shade, 1.0))


# ── drawing ──────────────────────────────────────────────────────────────────
def _tank(Q):
    r = 12.0
    corner = lambda x, y, a, b: [Q((x + r * np.cos(t), y + r * np.sin(t))) for t in np.linspace(a, b, 12)]
    bottom = corner(TANK_X0 + r, TANK_Y1 - r, np.pi, np.pi / 2) + corner(TANK_X1 - r, TANK_Y1 - r, np.pi / 2, 0)
    wall = VMobject(stroke_color=TANK_LINE, stroke_width=2.2, fill_opacity=0)
    wall.set_points_as_corners([Q((TANK_X0, TANK_Y0)), *bottom, Q((TANK_X1, TANK_Y0))])
    left, right = Q((TANK_X0, WATER_Y)), Q((TANK_X1, WATER_Y))
    return VGroup(
        Polygon(left, *bottom, right, stroke_width=0, fill_color=WATER, fill_opacity=1).set_z_index(10),
        Line(left, right, stroke_color=ARM_LINE, stroke_width=1.6).set_z_index(11),
        wall.set_z_index(12),
    )


def _fixed_parts(Q):
    plate = Line(Q((TANK_X0 - 10, 40)), Q((TANK_X1 + 10, 40)), stroke_color=INK, stroke_width=2.4)
    motor = RoundedRectangle(corner_radius=U(4), width=U(40), height=U(26), fill_color=INK, fill_opacity=1)
    input_line = Line(Q(U_END), Q((BASE[0] - 21, MOTOR_Y)), stroke_color=INK, stroke_width=1.6, stroke_opacity=0.5)
    node = Circle(radius=U(NODE_R), fill_color=WHITE, fill_opacity=1, stroke_color=ORANGE, stroke_width=3.0)
    return VGroup(
        _tank(Q),
        plate.set_z_index(15),
        motor.set_stroke(width=0).move_to(Q((BASE[0], MOTOR_Y))).set_z_index(16),
        input_line.set_z_index(15),
        node.move_to(Q(NODE)).set_z_index(17),
    )


def _base(Q, theta):
    """Rigid piece that holds the arm, and the motor shaft with a tick at its angle."""
    along, across = np.array([np.sin(theta), np.cos(theta)]), np.array([np.cos(theta), -np.sin(theta)])
    w = HALF_WIDTH + 5.0
    corners = [Q(BASE + a * along + b * across) for a, b in ((-2, -w), (18, -w), (18, w), (-2, w))]
    clamp = Polygon(*corners, fill_color=INK, fill_opacity=1, stroke_width=0)
    hub = Circle(radius=U(9), fill_color=INK, fill_opacity=1, stroke_width=0).move_to(Q(BASE))
    tick = Line(Q(BASE), Q(BASE + 8 * along), stroke_color=WHITE, stroke_width=2.4)
    return VGroup(clamp.set_z_index(16), hub.set_z_index(17), tick.set_z_index(18))


def _arm(Q, sim, k):
    psi, theta, h = sim.psi[k], sim.theta[k], LENGTH / N_LINKS
    centre = np.vstack([BASE, BASE + np.cumsum(np.column_stack([h * np.sin(psi), h * np.cos(psi)]), 0)])
    angle = np.r_[theta, 0.5 * (psi[:-1] + psi[1:]), psi[-1]]
    normal = np.column_stack([np.cos(angle), -np.sin(angle)])
    width = HALF_WIDTH * (1 - (1 - TAPER) * np.arange(N_LINKS + 1) / N_LINKS) + 0.8

    left, right = centre - normal * width[:, None], centre + normal * width[:, None]
    forward = np.array([np.sin(psi[-1]), np.cos(psi[-1])])
    tip = [
        centre[-1] + forward * width[-1] * np.sin(a) + normal[-1] * width[-1] * np.cos(a)
        for a in np.linspace(0, np.pi, 9)[1:-1]
    ]
    body = VMobject(fill_color=ARM, fill_opacity=1, stroke_color=ARM_LINE, stroke_width=1.4)
    body.set_points_smoothly([Q(q) for q in np.vstack([right, tip, left[::-1], right[:1]])])

    lines, sensors = VGroup(), VGroup()
    for i, (j, shade) in enumerate(zip(sim.joints, sim.shade[k])):
        side = 1 if i % 2 == 0 else -1
        q = centre[j] + side * normal[j] * width[j] * 0.55
        end = NODE - (NODE - q) / np.linalg.norm(NODE - q) * NODE_R
        lines.add(Line(Q(q), Q(end), stroke_color=ORANGE, stroke_width=1.6, stroke_opacity=0.85))
        dot = Circle(
            radius=U(5.2), fill_color=E.node_color(shade), fill_opacity=1, stroke_color=WHITE, stroke_width=1.4
        )
        sensors.add(dot.move_to(Q(q)))
    return VGroup(lines.set_z_index(13), body.set_z_index(14), _base(Q, theta), sensors.set_z_index(18))


def soft_arm(clock, at, size=1):
    """clock: the running time (s); at: centre of the panel (slide px); size: scale around it (1: 540 x 400 px)."""
    sim = _simulate()
    Q = lambda q: P(at[0] - 270 + q[0], at[1] - 200 + q[1])
    frame = lambda: int(round(clock.get_value() * FPS)) % N_FRAMES
    sized = lambda m: m if size == 1 else m.scale(size, about_point=P(*at))
    return VGroup(sized(_fixed_parts(Q)), redrawn(lambda: sized(_arm(Q, sim, frame()))))
