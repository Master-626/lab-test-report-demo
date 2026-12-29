"""Workbook views and filterable detail sheets built from the same measurements."""

from dataclasses import astuple, fields

import xlsxwriter
from PIL import Image

from .cleaning import Issue, Log, Point
from .presentation import (
    FONT,
    FORMULAS,
    INK,
    MUTED,
    PALE,
    TEAL,
    band,
    capability_note,
    kpis,
    num,
    percent,
    status_colors,
    text,
    yield_note,
)

WHITE = "FFFFFF"
HEADERS = {
    Point: (
        [
            "来源文件",
            "工作表",
            "原始行",
            "样品编号",
            "参数",
            "实测值",
            "单位",
            "频率 (Hz)",
            "时间 (min)",
            "温度 (°C)",
            "规格编号",
            "LSL",
            "USL",
            "目标",
            "判定",
        ],
        [
            "Source file",
            "Sheet",
            "Row",
            "Sample ID",
            "Parameter",
            "Reading",
            "Unit",
            "Freq. (Hz)",
            "Time (min)",
            "Temp. (°C)",
            "Spec ID",
            "LSL",
            "USL",
            "Target",
            "Result",
        ],
    ),
    Log: (
        [
            "来源文件",
            "工作表",
            "表头行",
            "元信息行",
            "空行",
            "重复行",
            "单位换算",
            "缺失",
            "无效",
            "保留",
            "未判定",
        ],
        [
            "Source file",
            "Sheet",
            "Header row",
            "Metadata",
            "Blank",
            "Duplicates",
            "Converted",
            "Missing",
            "Invalid",
            "Kept",
            "Unrated",
        ],
    ),
    Issue: (
        ["来源文件", "工作表", "原始行", "字段", "原始内容", "原因"],
        ["Source file", "Sheet", "Row", "Field", "Original value", "Reason"],
    ),
}
WIDTHS = {
    Point: [24, 14, 12, 15, 17, 16, 10, 16, 15, 15, 29, 11, 11, 11, 15],
    Log: [24, 15, 15, 18, 15, 15, 16, 13, 13, 13, 14],
    Issue: [24, 14, 14, 18, 24, 34],
}


class Workbook:
    def __init__(self, book, data, lang):
        self.book, self.data, self.lang = book, data, lang
        self.styles = {}
        book.set_properties(
            {"author": "DEMO", "title": self.t("电子参数测试报告", "Electrical test report")}
        )
        self.header = self.fmt(WHITE, INK, True)
        self.tag = self.fmt(TEAL, PALE, True, align="left", indent=1)
        self.title = self.fmt(INK, WHITE, True, 18, align="left")
        self.note = self.fmt(MUTED, WHITE, size=10, align="left", text_wrap=True)

    def t(self, zh, en):
        return text(self.lang, zh, en)

    def fmt(self, color=INK, bg=WHITE, bold=False, size=10, align="center", **other):
        style = dict(
            font_name=FONT,
            font_size=size,
            font_color="#" + color,
            bg_color="#" + bg,
            bold=bold,
            align=align,
            valign="vcenter",
            **other,
        )
        key = tuple(style.items())
        if key not in self.styles:
            self.styles[key] = self.book.add_format(style)
        return self.styles[key]

    def sheet(self, name, widths, landscape=True):
        sheet = self.book.add_worksheet(name)
        sheet.hide_gridlines(2)
        sheet.set_paper(9)
        sheet.set_margins(0.32, 0.32, 0.36, 0.44)
        sheet.set_footer(f"&LTR   {self.data.run_id}&R&P / &N", {"margin": 0.15})
        sheet.center_horizontally()
        sheet.set_zoom(90)
        if landscape:
            sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        for i, width in enumerate(widths):
            sheet.set_column(i, i, width)
        return sheet

    def verdicts(self, sheet, first, last, col):
        for verdict in ("FAIL", "PASS"):
            fg, bg = status_colors(verdict)
            condition = self.book.add_format(
                {"font_color": "#" + fg, "bg_color": "#" + bg, "bold": True}
            )
            sheet.conditional_format(
                first,
                col,
                last,
                col,
                {"type": "cell", "criteria": "==", "value": f'"{verdict}"', "format": condition},
            )

    def summary(self):
        t, data = self.t, self.data
        sheet = self.sheet("Summary", [20, 8, 9, 9, 12, 14, 11, 12, 12, 10, 10, 11])
        sheet.set_tab_color("#" + TEAL)
        sheet.fit_to_pages(1, 1)
        sheet.set_default_row(21)
        sheet.set_row(0, 22)
        sheet.merge_range(
            0,
            0,
            0,
            11,
            "QA     /     "
            + t("测试摘要", "SUMMARY")
            + "                                      TR   "
            + data.run_id,
            self.tag,
        )
        sheet.set_row(1, 38)
        sheet.merge_range(1, 0, 1, 11, t("电子参数测试报告", "Electrical test report"), self.title)
        sheet.set_row(3, 31)
        for i, (label, value) in enumerate(kpis(data, self.lang)):
            bg = "1D3F5D" if i % 2 else INK
            color = "FFAD9F" if i in (0, 3) and data.failures else ("76E7CA" if i <= 1 else WHITE)
            sheet.merge_range(2, 3 * i, 2, 3 * i + 2, label, self.fmt("C9DCEB", bg, True))
            if i == 1:
                value = data.overall["yield_pct"] / 100
            elif i > 1:
                value = int(value)
            sheet.merge_range(
                3,
                3 * i,
                3,
                3 * i + 2,
                value,
                self.fmt(color, bg, True, 17, num_format="0.00%" if i == 1 else "General"),
            )
        sheet.set_row(4, 29)
        sheet.merge_range(4, 0, 4, 11, yield_note(data, self.lang), self.note)
        labels = t(
            [
                "参数",
                "单位",
                "点数",
                "超限",
                "良率",
                "均值",
                "样本 s",
                "最小值",
                "最大值",
                "Cp",
                "Cpk",
                "判定",
            ],
            [
                "Parameter",
                "Unit",
                "Tested",
                "Failed",
                "Yield",
                "Mean",
                "Std. dev.",
                "Min",
                "Max",
                "Cp",
                "Cpk",
                "Result",
            ],
        )
        sheet.write_row(5, 0, labels, self.header)
        for i, row in enumerate(data.summary, 6):
            pct = row["yield_pct"]
            values = [
                row["name_" + self.lang],
                row["unit"],
                row["n"],
                row["failed"],
                pct / 100 if pct is not None else None,
                *[row[k] for k in ("mean", "sigma", "min", "max", "cp", "cpk", "status")],
            ]
            for j, val in enumerate(values):
                bg = WHITE if i % 2 else PALE
                style = "0.00%" if j == 4 else "0.000" if 5 <= j <= 10 else "General"
                sheet.write(
                    i,
                    j,
                    val if val is not None else "—",
                    self.fmt(bg=bg, num_format=style, shrink=True),
                )
        last = 5 + len(data.limits)
        self.verdicts(sheet, 6, last, 11)
        sheet.set_row(last + 1, 8)
        sheet.merge_range(
            last + 2,
            0,
            last + 2,
            11,
            t("判定规格   /   含边界值", "Acceptance limits   /   Inclusive"),
            self.tag,
        )
        headers = t(
            ["参数", "适用范围", "单位", "LSL", "目标", "USL"],
            ["Parameter", "Range", "Unit", "LSL", "Target", "USL"],
        )
        limits = [
            [s.name(self.lang), band(s, self.lang), s.unit, s.lsl, s.target, s.usl]
            for s in data.limits
        ]
        for i, values in enumerate([headers, *limits]):
            for j, value in enumerate(values):
                style = self.header if not i else self.fmt(bg=PALE if i % 2 else WHITE, shrink=True)
                sheet.merge_range(last + 3 + i, j * 2, last + 3 + i, j * 2 + 1, value, style)
        end = last + 4 + len(limits)
        sheet.set_row(end, 26)
        sheet.merge_range(end, 0, end, 11, FORMULAS, self.fmt(TEAL, WHITE, True, align="left"))
        sheet.set_row(end + 1, 31)
        sheet.merge_range(end + 1, 0, end + 1, 11, capability_note(self.lang), self.note)
        sheet.print_area(0, 0, end + 1, 11)
        sheet.freeze_panes(6, 1)

    def details(self, name, cls, records):
        keys = [f.name for f in fields(cls)]
        labels = keys if not self.lang else self.t(*HEADERS[cls])
        widths = [max(w, len(k) + 5) for w, k in zip(WIDTHS[cls], labels)]
        sheet = self.sheet(name, widths)
        sheet.freeze_panes(1, 1)
        sheet.repeat_rows(0)
        sheet.set_default_row(21)
        sheet.set_row(0, 27)
        sheet.set_tab_color("#" + (TEAL if cls == Point else MUTED))
        sheet.write_row(0, 0, labels, self.header)
        if records:
            sheet.autofilter(0, 0, len(records), len(labels) - 1)
        if records and cls == Point:
            self.verdicts(sheet, 1, len(records), len(labels) - 1)
        names = {s.key: s.name(self.lang) for s in self.data.limits}
        for i, record in enumerate(records, 1):
            values = list(astuple(record))
            if self.lang and cls == Point:
                values[4] = names.get(record.spec_id, self.t("增益", "Gain"))
            if self.lang == "zh" and cls == Issue:
                values[-1] = {
                    "missing": "缺失",
                    "invalid number": "数值解析失败",
                    "non-positive frequency": "频率非正",
                }.get(record.reason, record.reason)
            bg = PALE if i % 2 else WHITE
            for j, value in enumerate(values):
                sheet.write(
                    i, j, value, self.fmt(bg=bg, align="left" if j == 0 else "center", shrink=True)
                )

    def chart_caption(self, name):
        t = self.t
        kind = "drift" if name == "temperature_cycle" else name.split("_")[0]
        group = [row for row in self.data.summary if row["parameter"] == kind]
        captions = []
        for row in group:
            n, count, unit = row["n"], row["failed"], row["unit"]
            if name.endswith("_histogram"):
                metrics = [
                    t("均值 ", "Mean ") + num(row["mean"]) + " " + unit,
                    "s = " + num(row["sigma"]),
                    "Cp = " + num(row["cp"]),
                    "Cpk = " + num(row["cpk"]),
                    t("良率 ", "Yield ") + percent(row["yield_pct"]),
                ]
            else:
                metrics = [
                    row["name_" + self.lang],
                    f"n = {n}",
                    f"LSL {num(row['lsl'])} {unit}",
                    f"USL {num(row['usl'])} {unit}",
                    t(f"超限 {count} 点", f"{count} out of spec"),
                ]
            captions.append("     /     ".join(metrics))
        return "\n".join(captions)

    def figures(self, charts):
        t = self.t
        sheet = self.sheet(t("图表", "Charts"), [12] * 8, landscape=False)
        sheet.set_tab_color("#" + INK)
        sheet.set_print_scale(96)
        sheet.set_column_pixels(0, 7, 90)
        # At 96 screen dpi, 720 px fit the A4 printable width.
        chart_names = {
            "resistance": t("电阻", "Resistance"),
            "capacitance": t("电容", "Capacitance"),
            "gain": t("增益扫频", "Gain sweep"),
            "temperature": t("温度循环", "Thermal cycle"),
        }
        breaks = []
        for index, (name, path) in enumerate(charts.items()):
            offset = index * 3
            if index and index % 2 == 0:
                breaks.append(offset)
            sheet.set_row_pixels(offset, 38)
            label = f"  {index + 1:02}    /    " + chart_names[name.split("_")[0]]
            sheet.merge_range(offset, 0, offset, 7, label, self.fmt(WHITE, INK, True, 12, "left"))
            with Image.open(path) as image:
                factor = (704 / image.width) * (image.info.get("dpi", (96, 96))[0] / 96)
                height = round(image.height / image.width * 704)
            sheet.set_row_pixels(offset + 1, height + 20)
            caption = self.chart_caption(name)
            sheet.set_row_pixels(offset + 2, max(60, 26 * (1 + caption.count("\n"))))
            sheet.merge_range(
                offset + 2,
                0,
                offset + 2,
                7,
                caption,
                self.fmt(TEAL, PALE, True, 10, text_wrap=True),
            )
            sheet.insert_image(
                offset + 1,
                0,
                str(path),
                {
                    "x_scale": factor,
                    "y_scale": factor,
                    "x_offset": 8,
                    "y_offset": 10,
                    "description": label,
                    "object_position": 1,
                },
            )
        sheet.set_h_pagebreaks(breaks)
        sheet.print_area(0, 0, len(charts) * 3 - 1, 7)


def write_excel(path, data, lang=None, charts=None):
    with xlsxwriter.Workbook(
        path, {"strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        writer = Workbook(book, data, lang)
        t = writer.t
        if lang:
            writer.summary()
            writer.details(t("超规格明细", "Out of spec"), Point, data.failures)
            writer.figures(charts)
        writer.details(
            t("清洗后数据", "Cleaned data") if lang else "cleaned_data", Point, data.points
        )
        writer.details(t("清洗日志", "Cleaning log") if lang else "cleaning_log", Log, data.logs)
        writer.details(
            t("解析异常", "Parse issues") if lang else "parse_issues", Issue, data.issues
        )
