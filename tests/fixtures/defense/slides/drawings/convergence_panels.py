"""EFH of every trial of the search against the trial number, one panel per system, with the best so far (thesis
campaign data)."""

from types import SimpleNamespace

from sections.part4_hpo.figures.common import *

DOT_OPACITY = 0.7
FADE = 10  # trials a dot takes to appear
END = 512  # the last trial of all systems is 511


def _axes(k, box):
    ticks = None if k == 0 else [""] * 5
    return Axes2D(
        box,
        (0, 520),
        (0, 8),
        xticks=(0, 250, 500),
        yticks=(0, 2, 4, 6, 8),
        ytick_labels=ticks,
        em=EM_AX,
    )


def _staircase(ax, trial, best_so_far, upto, width):
    upto = min(upto, trial[-1])
    n = int(np.searchsorted(trial, upto, side="right"))
    points = [ax.p(trial[0], best_so_far[0])]
    for i in range(1, n):
        if best_so_far[i] > best_so_far[i - 1]:
            points += [ax.p(trial[i], best_so_far[i - 1]), ax.p(trial[i], best_so_far[i])]
    points.append(ax.p(max(upto, trial[0] + 1e-3), best_so_far[n - 1]))
    m = VMobject().set_points_as_corners(points)
    return m.set_stroke(HPO, width).set_fill(opacity=0).set_z_index(5)


def convergence_panels(
    trial,
    lefts=(260.0, 640.0, 1020.0, 1400.0),
    top=320.0,
    width=340.0,
    height=500.0,
    dot_radius=3.6,
    best_radius=8.5,
    line_width=3.6,
):
    """axes, dots and lines; dots and lines follow `trial`, a value that goes from 0 to END.
    marks90 and drops90 (90 % of the final best is reached), best_dots; left, right, top, bottom (of the
    panels), x90 (where 90 % is reached) and y(efh): slide px; last_trial; complete: value at which the last dot is opaque."""
    axes = [_axes(k, (lefts[k], top, width, height)) for k in range(len(SYS))]
    data = []
    for system in SYS:
        table = trials(system)
        efh = table.efh_lambda.values.astype(float)
        data.append((table.trial.values.astype(float), efh, np.maximum.accumulate(efh)))

    dots = VGroup(
        *[
            Dot(ax.p(t, y), radius=U(dot_radius), color=SYS_C[system], stroke_width=0, fill_opacity=0)
            for ax, system, (ts, ys, _) in zip(axes, SYS, data)
            for t, y in zip(ts, ys)
        ]
    ).set_z_index(3)
    dot_trial = np.concatenate([ts for ts, _, _ in data])

    def update_dots(m):
        opacity = DOT_OPACITY * np.clip((trial.get_value() - dot_trial) / FADE, 0, 1)
        for dot, a in zip(m.submobjects, opacity):
            dot.set_fill(opacity=float(a))

    def update_lines(m):
        m.submobjects = [_staircase(ax, ts, best, trial.get_value(), line_width) for ax, (ts, _, best) in zip(axes, data)]

    lines = VGroup().set_z_index(5)
    update_lines(lines)
    dots.add_updater(update_dots)
    lines.add_updater(update_lines)

    marks90, drops90, best_dots, x90 = VGroup(), VGroup(), VGroup(), []
    for ax, system, (ts, _, best_so_far) in zip(axes, SYS, data):
        t = n90(system)
        x, y = ax.px(t, best_so_far[np.searchsorted(ts, t)])
        x90.append(x)
        marks90.add(
            Circle(radius=U(8), stroke_color=HPO, stroke_width=3.2, fill_color=WHITE, fill_opacity=1).move_to(P(x, y))
        )
        drops90.add(
            DashedLine(
                ax.p(t, 0),
                ax.p(t, 7.05),
                dash_length=U(8),
                dashed_ratio=0.5,
                stroke_color=HPO_LIGHT,
                stroke_width=2.0,
            )
        )
        value, t = best(system)
        best_dots.add(Dot(ax.p(t, value), radius=U(best_radius), color=HPO))

    return SimpleNamespace(
        axes=VGroup(*[ax.mob for ax in axes]),
        dots=dots,
        lines=lines,
        marks90=marks90.set_z_index(7),
        drops90=drops90.set_z_index(4),
        best_dots=best_dots.set_z_index(7),
        left=list(lefts),
        right=[x + width for x in lefts],
        top=top,
        bottom=top + height,
        x90=x90,
        y=lambda efh: axes[0].px(0, efh)[1],
        last_trial=END,
        complete=END + FADE,
    )
