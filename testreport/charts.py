"""Render print-ready, static figures without a GUI backend."""

from collections import defaultdict
from threading import Lock

import matplotlib as mpl
import numpy as np
from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator, NullFormatter

from .presentation import FONT, num, text

INK, TEAL, MUTED = "#142F4C", "#007C75", "#4C657C"
RED, GOLD, BLUE = "#C4434E", "#AC650B", "#3565AA"
BAND = "#E0F5EF"
# Matplotlib's style and font machinery is process-global under Streamlit.
_RENDER = Lock()


def _base(title):
    fig = Figure(figsize=(9.2, 4.12), dpi=180, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(0.018, 0.922, title, fontsize=15, weight="bold", color=INK, va="center")
    ax = fig.add_axes([0.113, 0.182, 0.855, 0.632])
    _style(ax)
    return fig, ax


def _style(ax):
    ax.set_axisbelow(True)
    ax.grid(axis="y", lw=0.75, color="#DAE4EB")
    ax.tick_params(colors=MUTED, labelsize=10, length=0, pad=6)
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: num(x)))
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#BCCDD6")


def _legend(fig, ax):
    handles, labels = ax.get_legend_handles_labels()
    by_name = dict(zip(labels, handles))
    if not by_name:
        return
    fig.legend(
        by_name.values(),
        by_name.keys(),
        loc="center right",
        ncol=len(by_name),
        bbox_to_anchor=(0.982, 0.922),
        fontsize=9.5,
        handlelength=1.8,
        labelcolor=MUTED,
        columnspacing=1.3,
        handletextpad=0.55,
        borderaxespad=0,
        frameon=False,
    )


def _labels(ax, x, y):
    ax.set_xlabel(x, color=INK, labelpad=6)
    ax.set_ylabel(y, color=INK, labelpad=9)


def _limits(ax, rule, lang, vertical=False):
    line = ax.axvline if vertical else ax.axhline
    line(rule.lsl, color=RED, ls=(0, (4, 3)), lw=1.35, label="LSL / USL")
    line(rule.usl, color=RED, ls=(0, (4, 3)), lw=1.35)
    line(rule.target, color=BLUE, ls=(0, (6, 3, 1, 3)), lw=1.4, label=text(lang, "目标", "Target"))


def _outliers(ax, x, points, lang):
    idx = [i for i, p in enumerate(points) if p.status == "FAIL"]
    if idx:
        ax.scatter(
            [x[i] for i in idx],
            [points[i].value for i in idx],
            s=49,
            edgecolors="white",
            linewidth=0.85,
            color=RED,
            zorder=5,
            label=text(lang, "超规格", "Out of spec"),
        )


def _trend(points, rule, lang):
    fig, ax = _base(text(lang, "测量趋势", "Measurement trend"))
    y = [p.value for p in points]
    x = np.arange(1, len(y) + 1)
    ax.axhspan(rule.lsl, rule.usl, color=BAND, alpha=0.63, zorder=0)
    ax.plot(x, y, color=TEAL, lw=1.25, marker="o", markersize=2.6, label=rule.name(lang))
    _limits(ax, rule, lang)
    _outliers(ax, x, points, lang)
    ax.margins(x=0.015, y=0.12)
    ax.xaxis.set_major_locator(MaxNLocator(9, integer=True))
    _labels(ax, text(lang, "测量序号", "Measurement index"), f"{rule.name(lang)} ({rule.unit})")
    _legend(fig, ax)
    return fig


def _histogram(points, rule, stats, lang):
    heading = text(lang, "分布与正态拟合", "Distribution and normal fit")
    if not stats["sigma"]:
        heading = text(lang, "测量分布", "Distribution")
    fig, ax = _base(heading)
    y = [p.value for p in points]
    m, s = stats["mean"], stats["sigma"]
    low, high = min(min(y), rule.lsl), max(max(y), rule.usl)
    pad = (high - low) * 0.07
    if s:
        _, bins, _ = ax.hist(
            y,
            bins=min(36, max(8, round(np.sqrt(len(y)) * 1.35))),
            color="#37AC9D",
            edgecolor="white",
            linewidth=0.9,
        )
        x = np.linspace(low - pad, high + pad, 800)
        fitted = np.exp(-0.5 * ((x - m) / s) ** 2) / (s * np.sqrt(2 * np.pi))
        ax.plot(
            x,
            fitted * len(y) * (bins[1] - bins[0]),
            color=INK,
            lw=2,
            label=text(lang, "正态拟合", "Normal fit"),
        )
    else:
        ax.bar(m, len(y), width=pad, color=TEAL)
    _limits(ax, rule, lang, vertical=True)
    ax.set_xlim(low - pad, high + pad)
    ax.set_ylim(bottom=0, top=ax.get_ylim()[1] * 1.14)
    ax.yaxis.set_major_locator(MaxNLocator(5, integer=True))
    ax.ticklabel_format(style="plain", useOffset=False, axis="x")
    fig.text(
        0.44,
        0.922,
        f"Cpk   {num(stats['cpk'])}",
        fontsize=10,
        color="white",
        va="center",
        ha="center",
        weight="bold",
        bbox={"boxstyle": "round,pad=.38", "fc": INK, "ec": "none"},
    )
    _labels(ax, f"{rule.name(lang)} ({rule.unit})", text(lang, "频数", "Count"))
    _legend(fig, ax)
    return fig


def _series(points, attr):
    by_source = defaultdict(list)
    for p in points:
        by_source[p.source_file, p.sheet].append(p)
    for group in by_source.values():
        yield sorted(group, key=lambda p: getattr(p, attr))


def _gain(points, rules, lang):
    fig, ax = _base(text(lang, "增益扫频", "Gain sweep"))
    ax.set_xscale("log")
    values = [p.frequency_hz for p in points]
    for rule in rules:
        left, right = rule.min_hz or min(values), rule.max_hz or max(values)
        ax.fill_between(
            [left, right],
            rule.lsl,
            rule.usl,
            color="#BCE8DC",
            label=text(lang, "规格带", "Spec band"),
            zorder=1,
        )
        for level in (rule.lsl, rule.usl):
            ax.hlines(level, left, right, lw=1, color=TEAL, linestyles="--")
    for group in _series(points, "frequency_hz"):
        x = [p.frequency_hz for p in group]
        ax.plot(
            x,
            [p.value for p in group],
            color=INK,
            lw=1.9,
            marker="o",
            markersize=2,
            label=text(lang, "实测", "Measured"),
        )
        _outliers(ax, x, group, lang)
    ax.xaxis.set_major_formatter(
        FuncFormatter(
            lambda x, _: f"{x / 1e6:g}M" if x >= 1e6 else f"{x / 1000:g}k" if x >= 1e3 else f"{x:g}"
        )
    )
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(which="minor", length=2, color="#BCCDD6")
    ax.grid(axis="x", which="both", lw=0.55, alpha=0.5, color="#D6E4ED")
    ax.margins(x=0.02, y=0.11)
    # A narrow passband is hard to read alongside a much wider stopband.
    # Only insert the detail where there are no readings or limits behind it.
    first = min(rules, key=lambda r: r.min_hz or 0)
    if len(rules) > 1:
        low, high = ax.get_ylim()
        x0, x1 = np.log10(ax.get_xlim())
        right = 10 ** (x0 + 0.54 * (x1 - x0))
        floor = low + 0.71 * (high - low)
        window = [p for p in points if p.spec_id == first.key]
        clear = all(p.value > floor or p.frequency_hz > right for p in points)
        clear &= all(s.lsl > floor or s.min_hz > right for s in rules)
        if clear and len(window) > 1 and max(p.frequency_hz for p in window) <= right:
            detail = ax.inset_axes([0.1, 0.19, 0.405, 0.38], facecolor="white")
            detail.set_xscale("log")
            detail.axhspan(first.lsl, first.usl, color=BAND)
            for group in _series(window, "frequency_hz"):
                xs = [p.frequency_hz for p in group]
                detail.plot(xs, [p.value for p in group], color=TEAL, lw=1.1)
                _outliers(detail, xs, group, lang)
            detail.margins(y=0.14, x=0.025)
            detail.set_yticks([first.lsl, first.target, first.usl])
            detail.yaxis.set_major_formatter(FuncFormatter(lambda x, _: num(x)))
            detail.set_xticks(
                [first.min_hz, first.max_hz], [f"{first.min_hz:g} Hz", f"{first.max_hz:g} Hz"]
            )
            detail.set_title(
                text(lang, "局部放大", "Detail") + "  /  " + first.name(lang) + " (dB)",
                fontsize=9.5,
                color=INK,
                pad=6,
            )
            detail.tick_params(which="both", length=0, labelsize=8, colors=MUTED)
            detail.xaxis.set_minor_formatter(NullFormatter())
            for spine in detail.spines.values():
                spine.set_color("#BACEDA")
    _labels(
        ax,
        text(lang, "频率 (Hz) · 对数轴", "Frequency (Hz) · log scale"),
        text(lang, "增益 (dB)", "Gain (dB)"),
    )
    _legend(fig, ax)
    return fig


def _thermal(points, rule, lang):
    fig, ax = _base(text(lang, "温度循环与电压漂移", "Thermal cycle and drift"))
    ax.set_position([0.11, 0.181, 0.865, 0.359])
    top = fig.add_axes([0.11, 0.585, 0.865, 0.232], sharex=ax)
    _style(top)
    top.tick_params(labelbottom=False)
    top.yaxis.set_major_locator(MaxNLocator(3))
    top.set_ylabel(text(lang, "温度 (°C)", "Temp. (°C)"), color=GOLD, labelpad=7, weight="bold")
    ax.yaxis.set_major_locator(MaxNLocator(4))
    for group in _series(points, "time_min"):
        x = [p.time_min for p in group]
        top.plot(x, [p.temperature_c for p in group], color=GOLD, lw=1.65, marker=".", markersize=2)
        ax.plot(x, [p.value for p in group], color=TEAL, lw=1.55, marker=".", markersize=2)
        _outliers(ax, x, group, lang)
    _limits(ax, rule, lang)
    ax.margins(x=0.01, y=0.13)
    _labels(
        ax,
        text(lang, "经过时间 (min)", "Elapsed time (min)"),
        text(lang, "漂移", "Drift") + f" ({rule.unit})",
    )
    ax.yaxis.label.set_color(TEAL)
    ax.yaxis.label.set_weight("bold")
    _legend(fig, ax)
    return fig


def draw_charts(result, folder, lang):
    folder.mkdir(exist_ok=True, parents=True)
    paths = {}

    def save(name, fig):
        paths[name] = folder / (name + ".png")
        fig.savefig(paths[name], facecolor="white")
        fig.clear()

    with _RENDER:
        family = next(
            (
                name
                for name in [FONT, "Noto Sans CJK JP", "Microsoft YaHei", "PingFang SC"]
                if name in font_manager.get_font_names()
            ),
            None,
        )
        if not family and lang == "zh":
            raise RuntimeError("请安装 Noto Sans CJK SC 字体后再生成中文图表")
        with mpl.rc_context(
            {"font.family": family or "DejaVu Sans", "font.size": 11, "axes.unicode_minus": False}
        ):
            for rule, stats in zip(result.limits, result.summary):
                kind = rule.parameter
                points = [p for p in result.points if p.parameter == kind]
                if kind in ("resistance", "capacitance"):
                    save(kind + "_trend", _trend(points, rule, lang))
                    save(kind + "_histogram", _histogram(points, rule, stats, lang))
                elif kind == "gain" and "gain_sweep" not in paths:
                    rules = [s for s in result.limits if s.parameter == "gain"]
                    save("gain_sweep", _gain(points, rules, lang))
                elif kind == "drift":
                    save("temperature_cycle", _thermal(points, rule, lang))
    return paths
