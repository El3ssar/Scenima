"""A TPE search on a toy score with one hyperparameter (illustrative): the trials, their split into good and rest, and
the two densities. The run uses Optuna's own Parzen estimator; only the split quantile GAMMA is not Optuna's default."""

from functools import lru_cache
from types import SimpleNamespace

from optuna.distributions import FloatDistribution
from optuna.samplers._tpe.parzen_estimator import _ParzenEstimator, _ParzenEstimatorParameters
from optuna.samplers._tpe.sampler import default_weights

from sections.part4_hpo.figures.common import *
from deck.easing import smoothstep  # after the star import: Manim has its own smoothstep
from deck.stage import custom

# ── search ───────────────────────────────────────────────────────────────────
N_RANDOM, N_TRIALS = 10, 30
SEED, GAMMA, N_CANDIDATES, NOISE = 218, 0.25, 24, 0.025
GRID = np.linspace(0, 1, 401)
SPACE = {"x": FloatDistribution(0.0, 1.0)}
PARAMETERS = _ParzenEstimatorParameters(
    prior_weight=1.0,
    consider_magic_clip=True,
    consider_endpoints=False,
    weights=default_weights,
    multivariate=True,
)


def _score(x):
    x = np.asarray(x, float)
    return 0.08 + 1.0 * np.exp(-0.5 * ((x - 0.68) / 0.075) ** 2) + 0.55 * np.exp(-0.5 * ((x - 0.22) / 0.06) ** 2)


@lru_cache(None)
def _search():
    """xs, ys of all trials, and the state after n = 10 ... 30 trials."""
    rng = np.random.RandomState(SEED)
    xs = list(rng.uniform(0, 1, N_RANDOM))
    ys = list(_score(xs) + NOISE * rng.randn(N_RANDOM))
    states = {}
    for n in range(N_RANDOM, N_TRIALS + 1):
        x, y = np.array(xs), np.array(ys)
        n_good = int(np.ceil(GAMMA * n))
        order = np.argsort(-y, kind="stable")
        good = np.zeros(n, bool)
        good[order[:n_good]] = True
        l = _ParzenEstimator({"x": x[good]}, SPACE, PARAMETERS)
        g = _ParzenEstimator({"x": x[~good]}, SPACE, PARAMETERS)
        candidates = l.sample(rng, N_CANDIDATES)["x"]
        ratio = l.log_pdf({"x": candidates}) - g.log_pdf({"x": candidates})
        states[n] = SimpleNamespace(
            good=good,
            l=np.exp(l.log_pdf({"x": GRID})),
            g=np.exp(g.log_pdf({"x": GRID})),
            threshold=0.5 * (y[order[n_good - 1]] + y[order[n_good]]),
            x_next=float(candidates[int(np.argmax(ratio))]),
        )
        if n < N_TRIALS:
            xs.append(states[n].x_next)
            ys.append(float(_score(xs[-1]) + NOISE * rng.randn()))
    return np.array(xs), np.array(ys), states


# ── drawing ──────────────────────────────────────────────────────────────────
LEFT, WIDTH, BOTTOM = 960, 740, 840  # both panels share x; BOTTOM: base line of the densities
G_COLOR = "#8A93A3"
LABEL_GAP = 36  # smallest distance between the labels of the densities, px


def _dot(ax, i, color, n=N_RANDOM):
    """Trial i; dots are smaller when there are many (n trials)."""
    xs, ys, _ = _search()
    radius = 7.5 * (1 - 0.3 * smoothstep((n - 14) / 8))
    dot = Dot(ax.p(xs[i], ys[i]), radius=U(radius), color=color)
    return dot.set_stroke(WHITE, width=2.0, opacity=1.0).set_z_index(6 + 0.001 * i)


def _class_color(good):
    return HPO if good else REST


def _apart(y_l, y_g, top, bottom):
    """Heights of the two labels, kept inside the panel and LABEL_GAP apart."""
    y_l, y_g = np.clip([y_l, y_g], top, bottom)
    if abs(y_l - y_g) >= LABEL_GAP:
        return y_l, y_g
    upper = np.clip(0.5 * (y_l + y_g) - LABEL_GAP / 2, top, bottom - LABEL_GAP)
    return (upper, upper + LABEL_GAP) if y_l <= y_g else (upper + LABEL_GAP, upper)


def _marker(ax, x):
    """Dashed line and triangle at the next proposal."""
    px, top = ax.px(x, float(_score(x)))
    line = DashedLine(
        P(px, BOTTOM), P(px, top + 14), dash_length=U(8), dashed_ratio=0.5, stroke_color=HPO, stroke_width=2.4
    )
    tip = Triangle(fill_color=HPO, fill_opacity=1, stroke_width=0).scale(U(9)).move_to(P(px, BOTTOM + 14))
    return VGroup(line, tip).set_z_index(5)


def toy_search(l_label, g_label, threshold_label):
    """axes, density_axes, score (hidden curve), dots (the random trials, not classified), colors (of their classes);
    counters: "n = 0", "n = 1"...; first: l, g, area, threshold and marker after the random trials; label_at: places
    (slide px) of the labels then; state(k): everything drawn after k trials, k between 10 and 30 (between two whole
    numbers: the next trial drops, then the split follows), with copies of the labels next to what they name."""
    xs, _, states = _search()
    ax = Axes2D((LEFT, 250, WIDTH, 380), (0, 1), (0, 1.25), em=EM_AX)
    density_ax = Axes2D((LEFT, 700, WIDTH, BOTTOM - 700), (0, 1), (0, 1.12), em=EM_AX)
    density_ax.mob.remove(density_ax.mob[1])  # no y axis

    def densities(l, g):
        scale = 1 / max(l.max(), g.max())
        l, g = l * scale, g * scale
        area = VMobject().set_points_as_corners(
            [density_ax.p(0, 0), *[density_ax.p(x, y) for x, y in zip(GRID, l)], density_ax.p(1, 0), density_ax.p(0, 0)]
        )
        y_l, y_g = _apart(density_ax.px(1, l[-1])[1], density_ax.px(1, g[-1])[1], 706, BOTTOM - 10)
        x = LEFT + WIDTH + 14
        return SimpleNamespace(
            label_at=SimpleNamespace(l=(x, y_l), g=(x, y_g)),
            l=density_ax.curve(GRID, l, color=HPO, width=3.4).set_z_index(4),
            area=area.set_stroke(width=0).set_fill(HPO_PALE, 0.85).set_z_index(2),
            g=density_ax.curve(GRID, g, color=G_COLOR, width=3.0).set_z_index(3),
        )

    def threshold(y):
        line = DashedLine(
            ax.p(0, y), ax.p(1, y), dash_length=U(10), dashed_ratio=0.55, stroke_color=HPO, stroke_width=2.2
        ).set_z_index(3)
        px, py = ax.px(1, y)
        return SimpleNamespace(line=line, label_at=(px + 12, py))

    @lru_cache(None)
    def counter(n):
        return place(tex(f"n = {n}", em=EM_LAB + 2, color=MUTED), LEFT + WIDTH, 232, "right")

    def state(k):
        n = min(int(np.floor(k + 1e-9)), N_TRIALS)
        last = n == N_TRIALS
        progress = 0 if last else k - n
        drop = smoothstep(progress / 0.4)
        split = smoothstep((progress - 0.4) / 0.6)
        old, new = states[n], states[n if last else n + 1]

        def mix(a, b):
            return (1 - split) * a + split * b

        dots = VGroup()
        for i in range(n):
            before, after = ManimColor(_class_color(old.good[i])), ManimColor(_class_color(new.good[i]))
            dots.add(_dot(ax, i, interpolate_color(before, after, split), n + split))
        if progress > 0:
            color = interpolate_color(ManimColor(CITE), ManimColor(_class_color(new.good[n])), split)
            dots.add(_dot(ax, n, color, n + split).scale(0.4 + 0.6 * drop).set_opacity(drop))

        marker = _marker(ax, old.x_next).set_opacity(1 - drop)
        next_marker = _marker(ax, new.x_next).set_opacity(split)

        d, t = densities(mix(old.l, new.l), mix(old.g, new.g)), threshold(mix(old.threshold, new.threshold))
        number = counter(n + 1 if progress > 0 else n).copy()
        labels = VGroup(place(l_label.copy(), *d.label_at.l, "left"), place(g_label.copy(), *d.label_at.g, "left"))
        t_label = place(threshold_label.copy(), *t.label_at, "left")
        return VGroup(*dots, d.l, d.area, d.g, labels, t.line, t_label, marker, next_marker, number)

    s = states[N_RANDOM]
    d, t = densities(s.l, s.g), threshold(s.threshold)
    return SimpleNamespace(
        axes=ax.mob,
        density_axes=density_ax.mob,
        score=ax.curve(GRID, _score(GRID), color=LIGHT, width=3.0).set_z_index(1),
        dots=[_dot(ax, i, CITE) for i in range(N_RANDOM)],
        colors=[_class_color(good) for good in states[N_RANDOM].good],
        counters=[counter(n).copy() for n in range(N_RANDOM + 1)],
        first=SimpleNamespace(l=d.l, g=d.g, area=d.area, threshold=t.line, marker=_marker(ax, s.x_next).set_opacity(1)),
        label_at=SimpleNamespace(l=d.label_at.l, g=d.label_at.g, threshold=t.label_at),
        state=state,
    )


def count_trials(counter, numbers, time=None):
    """Verb: the counter becomes the next number at once, at equal intervals."""
    change = 0.0045
    return custom(
        lambda t: [
            Succession(
                *[x for m in numbers for x in (Transform(counter, m, run_time=change), Wait(t / len(numbers) - change))]
            )
        ],
        time=time,
    )
