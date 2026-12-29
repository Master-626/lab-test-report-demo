"""Shared presentation conventions for the bilingual documents."""

INK = "142F4C"
TEAL = "007C75"
MUTED = "4C657C"
LINE = "DCE6EB"
PALE = "F1F6F9"
MINT = "DDF5EE"
RED = "B72F3F"
ROSE = "FDE8E7"
FONT = "Noto Sans CJK SC"


def text(lang, zh, en):
    return zh if lang == "zh" else en


def num(x, decimals=3):
    if x is None:
        return "—"
    if x and (abs(x) < 10 ** (-decimals) or abs(x) >= 1e7):
        return f"{x:.3g}"
    return f"{x:.{decimals}f}".rstrip("0").rstrip(".")


def percent(x):
    return f"{x:.2f}%" if x is not None else "—"


def freq(x):
    if x >= 1e6:
        return num(x / 1e6) + " MHz"
    if x >= 1000:
        return num(x / 1000) + " kHz"
    return num(x) + " Hz"


def band(limit, lang):
    if limit.min_hz is None:
        return text(lang, "全部", "All")
    return f"{freq(limit.min_hz)} – {freq(limit.max_hz)}"


def status_colors(status):
    return {"PASS": (TEAL, MINT), "FAIL": (RED, ROSE)}.get(status, (MUTED, PALE))


def kpis(result, lang):
    overall = result.overall
    return [
        (text(lang, "总体判定", "Overall"), overall["status"]),
        (text(lang, "测量点良率", "Point yield"), percent(overall["yield_pct"])),
        (text(lang, "判定点数", "Evaluated"), str(overall["n"])),
        (text(lang, "超规格点", "Out of spec"), str(overall["failed"])),
    ]


def counted(n, singular):
    return f"{n} {singular}" + ("" if n == 1 else "s")


def yield_note(result, lang):
    o = result.overall
    if not o["unrated"]:
        return text(
            lang,
            f"按测量点计算良率，{o['passed']} / {o['n']} 点合格。",
            f"Yield is per point, with {o['passed']} of {o['n']} passing.",
        )
    return text(
        lang,
        f"保留 {o['retained']} 点，其中 {o['unrated']} 点在指定频段外，仅供观察。"
        f"按测量点计算良率，{o['passed']} / {o['n']} 点合格。",
        f"Retained {counted(o['retained'], 'point')}, including {o['unrated']} outside the specified bands. "
        f"Yield is per point, with {o['passed']} of {o['n']} passing.",
    )


FORMULAS = (
    "s = √[Σ(xᵢ − x̄)² / (n − 1)]     Cp = (USL − LSL) / (6s)     Cpk = min(USL − x̄, x̄ − LSL) / (3s)"
)


def capability_note(lang):
    return text(
        lang,
        "s 为样本标准差。n < 2 或 s = 0 时不报告 Cp、Cpk。扫频和温循数据随工况变化，能力指数仅作描述。",
        "s is the sample standard deviation. Cp and Cpk are omitted if n < 2 or s = 0. "
        "They are descriptive only for sweeps and thermal cycles with changing conditions.",
    )
