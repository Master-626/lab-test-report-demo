"""Recreate the synthetic exports and the two equivalent limit files offline."""

import argparse
import csv
from datetime import datetime
from pathlib import Path

import numpy as np
import xlsxwriter
import yaml

ROOT = Path(__file__).resolve().parents[1]
SEED = 731904
LIMITS = [
    {
        "parameter": "resistance",
        "unit": "Ω",
        "lsl": 9900,
        "usl": 10100,
        "target": 10000,
        "name_zh": "电阻",
        "name_en": "Resistance",
    },
    {
        "parameter": "capacitance",
        "unit": "nF",
        "lsl": 95,
        "usl": 105,
        "target": 100,
        "name_zh": "电容",
        "name_en": "Capacitance",
    },
    {
        "parameter": "gain",
        "unit": "dB",
        "lsl": 19,
        "usl": 21,
        "target": 20,
        "name_zh": "通带增益",
        "name_en": "Passband gain",
        "min_hz": 100,
        "max_hz": 10000,
    },
    {
        "parameter": "gain",
        "unit": "dB",
        "lsl": -65,
        "usl": -15,
        "target": -40,
        "name_zh": "阻带增益",
        "name_en": "Stopband gain",
        "min_hz": 100000,
        "max_hz": 1000000,
    },
    {
        "parameter": "drift",
        "unit": "mV",
        "lsl": -8,
        "usl": 8,
        "target": 0,
        "name_zh": "电压漂移",
        "name_en": "Voltage drift",
    },
]


def workbook(path):
    book = xlsxwriter.Workbook(path)
    book.set_properties({"created": datetime(2026, 1, 1), "author": "DEMO"})
    return book


def formats(book):
    base = {"font_name": "Noto Sans CJK SC", "valign": "vcenter", "font_size": 11}
    title = book.add_format(dict(base, bold=True, font_color="white", bg_color="#163355"))
    header = book.add_format(dict(base, bold=True, font_color="#0A635F", bg_color="#DDF4EF"))
    return title, header


def write_specs(folder):
    folder.mkdir(parents=True, exist_ok=True)
    data = yaml.safe_dump({"limits": LIMITS}, sort_keys=False, allow_unicode=True)
    (folder / "spec_limits.yaml").write_text(data, encoding="utf-8")
    with workbook(folder / "spec_limits.xlsx") as book:
        sheet = book.add_worksheet("Limits")
        _, head = formats(book)
        head.set_align("center")
        keys = list(dict.fromkeys(k for limit in LIMITS for k in limit))
        sheet.set_paper(9)
        sheet.set_landscape()
        sheet.fit_to_pages(1, 1)
        sheet.set_margins(0.35, 0.35, 0.45, 0.45)
        sheet.center_horizontally()
        sheet.hide_gridlines(2)
        for i, width in enumerate([19, 10, 12, 12, 12, 16, 21, 14, 14]):
            sheet.set_column(i, i, width)
        body = [
            book.add_format(
                {
                    "font_name": "Noto Sans CJK SC",
                    "font_size": 10,
                    "valign": "vcenter",
                    "align": "center",
                    "font_color": "#163355",
                    "bg_color": bg,
                }
            )
            for bg in ("#F1F6F9", "#FFFFFF")
        ]
        sheet.write_row(0, 0, keys, head)
        sheet.set_row(0, 26)
        for row, limit in enumerate(LIMITS, 1):
            sheet.write_row(row, 0, [limit.get(k) for k in keys], body[row % 2])
            sheet.set_row(row, 22)
        sheet.freeze_panes(1, 1)
        sheet.autofilter(0, 0, len(LIMITS), len(keys) - 1)


def dirty(rows):
    """Keep the defects near the top so that the source is easy to audit."""
    rows = [list(row) for row in rows]
    rows[4][-1] = "N/A"
    rows[8][-1] = ""
    rows[17][-1] = "ERR:OVR"
    rows.insert(3, rows[2].copy())
    rows.insert(6, [])
    rows.insert(37, [])
    return rows


def resistance(i, x, bare=False):
    return [
        f"{x:.2f} Ω",
        f"{x / 1e3:.5f} kΩ",
        f"{x / 1e6:.8f} MΩ",
        round(x / 1e3 if bare else x, 6),
    ][i % 4]


def capacitance(i, x, bare=False):
    return [
        f"{x:.3f} nF",
        f"{x / 1e3:.6f} uF",
        f"{x * 1e3:.1f} pF",
        round(x / 1e3 if bare else x, 6),
    ][i % 4]


def write_csv(path, title, settings, header, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as out:
        csv.writer(out, lineterminator="\n").writerows(
            [
                [title],
                ["Mode 模式", settings, "SYNTHETIC"],
                ["Batch 批次", "DEMO-A", "Rev 1.0"],
                [],
                header,
                *dirty(rows),
            ]
        )


def generate(root):
    rng = np.random.default_rng(SEED)
    folder = root / "sample_inputs"
    folder.mkdir(parents=True, exist_ok=True)
    write_specs(root / "specs")
    r = rng.normal(10006, 26, 120)
    r[6], r[78] = 10132, 9874.5
    c = np.clip(rng.normal(100.23, 1.12, 104), 95.3, 104.8)
    write_csv(
        folder / "01_resistance.csv",
        "DMM-01 / 直流电阻导出",
        "4-WIRE · 10 kΩ",
        ["样品编号", "Channel 通道", "Resistance (Ω)"],
        [[f"R-{i + 1:03}", f"CH{1 + i % 2}", resistance(i, v)] for i, v in enumerate(r)],
    )
    write_csv(
        folder / "02_capacitance.csv",
        "LCR-02 / Capacitance",
        "1 kHz · 1 V",
        ["Sample ID", "工位", "电容值 [nF]"],
        [[f"C-{i + 1:03}", "B", capacitance(i, v)] for i, v in enumerate(c)],
    )
    # Transition band is intentionally outside both tested windows.
    f = np.logspace(2, 6, 161)
    g = 20 + 0.18 * np.sin(np.log(f) * 5) + rng.normal(0, 0.08, len(f))
    g -= 37 * np.maximum(0, np.log10(f / 1e4))
    g[52], g[121] = 18.43, -13.2
    freq = [
        [f"G-{i + 1:03}", f"{v / 1000:.7f} kHz" if i % 3 else round(v, 4), f"{g[i]:.3f} dB"]
        for i, v in enumerate(f)
    ]
    write_csv(
        folder / "03_gain.csv",
        "FRA-03 / 扫频导出",
        "LOG · AC",
        ["Point ID", "频率 Frequency (Hz)", "Gain 增益 / dB"],
        freq,
    )
    cycle = []
    for i in range(145):
        phase = i % 48
        temp = np.interp(phase, [0, 7, 17, 31, 41, 48], [25, -20, -20, 70, 70, 25])
        temp += rng.normal(0, 0.42)
        drift = (temp - 25) * 0.119 + rng.normal(0, 0.38)
        drift = {36: 9.21, 106: -8.69}.get(i, drift)
        cycle.append(
            [
                f"T-{i + 1:03}",
                i * 5 if i % 3 else f"{i * 300} s",
                f"{temp:.2f} " + ("℃" if i % 2 else "°C"),
                f"{drift:.3f} mV" if i % 2 else f"{drift / 1e3:.6f} V",
            ]
        )
    write_csv(
        folder / "04_cycle.csv",
        "TEMP-04 / Thermal cycle",
        "3 CYCLES",
        ["序号", "Elapsed (min)", "温度 (℃)", "电压漂移 [mV]"],
        cycle,
    )
    with workbook(folder / "05_batch.xlsx") as book:
        title, head = formats(book)
        for kind, header, readings, format_value in [
            ("R", "电阻值 (kΩ)", rng.normal(9993, 25, 48), resistance),
            ("C", "Capacitance [uF]", np.clip(rng.normal(99.96, 1.06, 48), 96, 104), capacitance),
        ]:
            if kind == "R":
                readings[26] = 10110.2
            sheet = book.add_worksheet(f"Lot-B-{kind}")
            sheet.set_paper(9)
            sheet.fit_to_pages(1, 1)
            sheet.center_horizontally()
            sheet.set_margins(0.3, 0.3, 0.3, 0.3)
            sheet.merge_range(
                "A1:C1", f"DEMO-B    /    复测记录    ·    {kind}    /    SYNTHETIC", title
            )
            sheet.set_row(0, 30)
            sheet.set_column(0, 2, 25)
            sheet.write_row(1, 0, ["模拟仪器", "自动量程", "LOT-B"])
            sheet.write_row(3, 0, ["样本号", "工位 Station", header], head)
            sheet.set_row(3, 24)
            sheet.freeze_panes(4, 0)
            rows = [
                [f"B-{kind}-{i + 1:03}", "02", format_value(i, x, True)]
                for i, x in enumerate(readings)
            ]
            for i, row in enumerate(dirty(rows), 4):
                sheet.write_row(i, 0, row)
                sheet.set_row(i, 17)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Destination project directory")
    generate(parser.parse_args().root)
