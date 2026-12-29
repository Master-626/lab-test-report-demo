"""A4 report with editable tables, repeated headers and high-resolution plots."""

from datetime import UTC, datetime

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from .presentation import (
    FONT,
    FORMULAS,
    INK,
    LINE,
    MUTED,
    PALE,
    TEAL,
    band,
    capability_note,
    counted,
    kpis,
    num,
    percent,
    status_colors,
    text,
    yield_note,
)

WHITE = "FFFFFF"
WIDTH = 174


def element(name, **attrs):
    node = OxmlElement("w:" + name)
    for k, v in attrs.items():
        node.set(qn("w:" + k), str(v))
    return node


def run(p, message, size=10, color=INK, bold=False):
    r = p.add_run(str(message))
    r.font.name = "Carlito"
    r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = RGBColor.from_string(color)
    return r


def paint(cell, color):
    cell._tc.get_or_add_tcPr().append(element("shd", fill=color))
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def border(p, edge, color, size):
    line = element("pBdr")
    line.append(element(edge, val="single", sz=size, color=color, space=6))
    p._p.get_or_add_pPr().append(line)


def page_field(p, field):
    r = run(p, "", 9, TEAL, True)
    r._r.append(element("fldChar", fldCharType="begin"))
    cmd = element("instrText")
    cmd.text = field
    r._r.append(cmd)
    r._r.append(element("fldChar", fldCharType="end"))


class Report:
    def __init__(self, result, charts, lang):
        self.data, self.charts, self.lang = result, charts, lang
        self.doc = doc = Document()
        self.page = 0
        section = doc.sections[0]
        section.page_width, section.page_height = Mm(210), Mm(297)
        section.left_margin = section.right_margin = Mm(18)
        section.top_margin, section.bottom_margin = Mm(24), Mm(21)
        section.header_distance, section.footer_distance = Mm(10), Mm(10)
        style = doc.styles["Normal"]
        style.font.name = "Carlito"
        style.font.size = Pt(10)
        style.paragraph_format.space_after = Pt(0)
        style.paragraph_format.line_spacing = 1.1
        doc.core_properties.created = doc.core_properties.modified = datetime.now(UTC)
        doc.core_properties.author = "DEMO"
        doc.core_properties.last_modified_by = "DEMO"
        doc.core_properties.title = self.t("电子参数测试报告", "Electrical test report")
        doc.core_properties.comments = ""
        h, f = section.header.paragraphs[0], section.footer.paragraphs[0]
        for p in [h, f]:
            p.style = "Normal"
            p.paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH - 1), WD_TAB_ALIGNMENT.RIGHT)
        run(h, "QA    /    ", 11, TEAL, True)
        run(
            h,
            self.t("电子测试   ·   质量分析", "ELECTRICAL TESTING    /    QUALITY ANALYSIS"),
            9,
            INK,
            True,
        )
        run(h, "\t" + "TR   " + result.run_id, 9.5, MUTED, True)
        border(h, "bottom", TEAL, 12)
        run(
            f,
            self.t("本地演示版     /     测试数据分析", "LOCAL DEMO     /     TEST DATA ANALYSIS"),
            8.5,
            MUTED,
        )
        run(f, "\t", 9)
        page_field(f, "PAGE")
        run(f, "   /   ", 9, MUTED)
        page_field(f, "NUMPAGES")
        border(f, "top", LINE, 8)

    def t(self, zh, en):
        return text(self.lang, zh, en)

    def para(self, message, size=10.5, color=MUTED, bold=False, before=0, after=0, leading=1.22):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before, pf.space_after = Pt(before), Pt(after)
        pf.line_spacing = leading
        run(p, message, size + (0.6 if self.lang == "en" else 0), color, bold)
        return p

    def heading(self, section, title, subtitle=None):
        self.page += 1
        label = self.para(f"{self.page:02}     /     {section}", 10.5, TEAL, True, after=5)
        label.paragraph_format.page_break_before = self.page > 1
        label.paragraph_format.keep_with_next = True
        p = self.para(title, 32 if self.page == 1 else 23, INK, True, after=6, leading=1.12)
        p._p.get_or_add_pPr().append(element("outlineLvl", val=0))
        if subtitle:
            self.para(subtitle, 11, before=1, after=18)

    def sub(self, title, before=15):
        p = self.para(title, 14, INK, True, before=before, after=7)
        p.paragraph_format.keep_with_next = True

    def grid(self, widths, count):
        table = self.doc.add_table(rows=count, cols=len(widths))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        for column, width in zip(table.columns, widths):
            column.width = Mm(width / sum(widths) * WIDTH)
            for cell in column.cells:
                cell.width = column.width
        pr = table._tbl.tblPr
        margins = element("tblCellMar")
        for side, n in [("top", 28), ("bottom", 28), ("left", 65), ("right", 65)]:
            margins.append(element(side, w=n, type="dxa"))
        pr.append(margins)
        return table

    def table(self, header, rows, widths, size=9.5, height=24, left=(0,)):
        table = self.grid(widths, len(rows) + 1)
        table.rows[0]._tr.get_or_add_trPr().append(element("tblHeader", val="true"))
        for i, (row, entries) in enumerate(zip(table.rows, [header, *rows])):
            row.height = Pt(height + (1 if self.lang == "en" else 0))
            row._tr.get_or_add_trPr().append(element("cantSplit"))
            for j, (cell, value) in enumerate(zip(row.cells, entries)):
                fg = WHITE if not i else INK
                bg = INK if not i else (PALE if i % 2 else "FAFCFD")
                emphasis = not i or value in ("FAIL", "PASS")
                if value in ("FAIL", "PASS"):
                    fg, bg = status_colors(value)
                paint(cell, bg)
                p = cell.paragraphs[0]
                if j not in left:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.line_spacing = 1.05
                run(p, value, size + (0.4 if self.lang == "en" else 0), fg, emphasis)

    def note(self, title, body):
        self.para(title, 11.5, TEAL, True, before=14, after=4)
        self.para(body, 10.5, INK, leading=1.3)

    def cover(self):
        data, t = self.data, self.t
        o = data.overall
        self.heading(
            t("摘要", "EXECUTIVE SUMMARY"),
            self.doc.core_properties.title,
            t(
                f"{o['files']} 个源文件     /     {len(data.logs)} 张数据表     /     {len(data.limits)} 项判定规格",
                "     /     ".join(
                    [
                        counted(o["files"], "source file"),
                        counted(len(data.logs), "data table"),
                        counted(len(data.limits), "test limit"),
                    ]
                ),
            ),
        )
        metrics = self.grid([1, 1, 1, 1], 1).rows[0]
        metrics.height = Pt(70)
        for i, (cell, (k, v)) in enumerate(zip(metrics.cells, kpis(data, self.lang))):
            paint(cell, INK if i % 2 == 0 else "1C3B58")
            label = cell.paragraphs[0]
            label.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run(label, k, 10, "C9DCEB", True)
            value = cell.add_paragraph()
            value.alignment = WD_ALIGN_PARAGRAPH.CENTER
            tone = "FFAD9F" if i in (0, 3) and o["failed"] else ("76E7CA" if i <= 1 else WHITE)
            run(value, v, 23, tone, True)
        self.sub(t("各参数判定", "Results by parameter"), 22)
        self.table(
            t(
                ["参数", "单位", "判定点", "合格", "超限", "良率", "判定"],
                ["Parameter", "Unit", "Tested", "Passed", "Failed", "Yield", "Result"],
            ),
            [
                [
                    s["name_" + self.lang],
                    s["unit"],
                    s["n"],
                    s["passed"],
                    s["failed"],
                    percent(s["yield_pct"]),
                    s["status"],
                ]
                for s in data.summary
            ],
            [41, 16, 22, 22, 20, 27, 26],
            size=10.5,
            height=29,
        )
        self.para(yield_note(data, self.lang), 10, before=10)
        if data.failures:
            top = max(data.summary, key=lambda s: s["failed"])
            group = [p for p in data.failures if p.spec_id == top["spec_id"]]
            p = max(group, key=lambda v: max(v.value - v.usl, v.lsl - v.value))
            edge = "USL" if p.value > p.usl else "LSL"
            direction = "高于上限" if p.value > p.usl else "低于下限"
            diff = num(max(p.value - p.usl, p.lsl - p.value))
            loc = p.source_file + (f" / {p.sheet}" if p.sheet else "")
            self.note(
                t("优先复核", "Review priority"),
                t(
                    f"{top['name_zh']}有 {len(group)} 点超限。该组偏离规格最远的读数为 {num(p.value)} {p.unit}，"
                    f"{direction} {diff} {p.unit}。请复核 {loc} 第 {p.source_row} 行。其余记录见附录。",
                    f"{top['name_en']} has {counted(len(group), 'out-of-spec reading')}. The largest excursion in this group "
                    f"is {num(p.value)} {p.unit}, beyond the {edge} by {diff} {p.unit}. "
                    f"Check row {p.source_row} of {loc}. The appendix lists all exceptions.",
                ),
            )
        else:
            self.note(
                t("复核意见", "Review"),
                t(
                    "全部已判定点均在规格内，建议核对附录中剔除的记录。",
                    "All evaluated points met the limits. Review the exclusions in the appendix.",
                ),
            )
        self.note(
            t("数据完整性", "Data integrity"),
            t(
                f"去除 {data.total('duplicates')} 行重复记录。缺失 {data.total('missing')} 项，解析失败 {data.total('invalid')} 项，"
                "均未插值。异常明细保留原始行号。",
                f"Removed {counted(data.total('duplicates'), 'duplicate row')}. "
                f"Excluded {counted(data.total('missing'), 'missing reading')} and "
                f"{counted(data.total('invalid'), 'invalid reading')} without imputation. "
                "See the cleaning files for source rows.",
            ),
        )

    def method(self):
        t = self.t
        self.heading(t("方法", "METHOD"), t("规格与统计方法", "Limits and statistics"))
        self.sub(t("判定规格", "Acceptance limits"), 7)
        self.table(
            t(
                ["参数", "适用范围", "单位", "LSL", "目标", "USL"],
                ["Parameter", "Range", "Unit", "LSL", "Target", "USL"],
            ),
            [
                [
                    s.name(self.lang),
                    band(s, self.lang),
                    s.unit,
                    num(s.lsl),
                    num(s.target),
                    num(s.usl),
                ]
                for s in self.data.limits
            ],
            [39, 45, 18, 23, 26, 23],
        )
        self.para(
            t(
                "上下限均含边界。实测值按原精度判定，任一已判定点超限则总体为 FAIL。表内数值仅为展示而舍入。",
                "Limits are inclusive. Any failure makes the overall result FAIL. Decisions use unrounded readings. Displayed values are rounded.",
            ),
            10,
            before=8,
        )
        self.sub(t("统计结果", "Descriptive statistics"))
        self.table(
            t(
                ["参数", "均值", "样本 s", "最小值", "最大值", "Cp", "Cpk"],
                ["Parameter", "Mean", "Sample s", "Min", "Max", "Cp", "Cpk"],
            ),
            [
                [
                    s["name_" + self.lang],
                    *[num(s[k]) for k in ("mean", "sigma", "min", "max", "cp", "cpk")],
                ]
                for s in self.data.summary
            ],
            [36, 27, 23, 25, 25, 19, 19],
        )
        self.sub(t("过程能力计算", "Process capability"))
        self.para(FORMULAS, 10.5, TEAL, True, after=6)
        self.para(capability_note(self.lang), 10)
        self.note(
            t("统计范围", "Scope"),
            t(
                "同规格合并，含超限点。良率 = 合格点数 / 已判定点数 × 100%。"
                "能力指数不作为本报告的合格判据。",
                "Sources are pooled by limit, including failures. Yield = passed / evaluated × 100%. "
                "Unrated points are excluded. Capability indices do not determine acceptance.",
            ),
        )

    def figure(self, name):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.line_spacing = 1.0
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(self.charts[name]), width=Mm(WIDTH - 2))

    def distributions(self):
        t = self.t
        for s in self.data.summary:
            kind = s["parameter"]
            if kind not in ("resistance", "capacitance"):
                continue
            name = s["name_" + self.lang]
            self.heading(t("参数分析", "PARAMETER ANALYSIS"), f"{name}    /    {s['unit']}")
            self.table(
                t(
                    ["目标", "下限", "上限", "均值", "样本 s", "Cpk", "判定"],
                    ["Target", "LSL", "USL", "Mean", "Sample s", "Cpk", "Result"],
                ),
                [
                    [
                        *[num(s[k]) for k in ("target", "lsl", "usl", "mean", "sigma", "cpk")],
                        s["status"],
                    ]
                ],
                [24, 23, 23, 29, 25, 23, 27],
                left=(),
            )
            self.figure(kind + "_trend")
            self.figure(kind + "_histogram")
            if not s["sigma"]:
                self.para(
                    t(
                        "样本不足或读数无变化，省略正态拟合及能力指数。",
                        "Too few readings or no variation. The normal fit and capability indices are omitted.",
                    ),
                    10,
                    before=6,
                )
                continue
            self.para(
                t(
                    f"按源文件与原始行顺序展示 {s['n']} 点，其中 {s['failed']} 点超限。"
                    "拟合曲线按样本均值和标准差绘制，仅作分布参考。",
                    f"{counted(s['n'], 'reading')} in source order, including {s['failed']} out of spec. "
                    "The fit uses the sample mean and standard deviation for visual comparison only.",
                ),
                10,
                before=6,
            )

    def curves(self):
        t = self.t
        if not ({"gain_sweep", "temperature_cycle"} & self.charts.keys()):
            return
        self.heading(
            t("曲线分析", "RESPONSE CURVES"), t("工况与参数响应", "Response to test conditions")
        )
        if "gain_sweep" in self.charts:
            self.figure("gain_sweep")
            self.para(
                t(
                    "绿色区域为适用的增益规格带。频段外的点保留在曲线上，标为 UNRATED，不参与判定。",
                    "Shaded bands show the gain limits. Points outside the specified frequency windows remain visible and are marked UNRATED.",
                ),
                10,
                before=5,
            )
        if "temperature_cycle" in self.charts:
            self.figure("temperature_cycle")
            self.para(
                t(
                    "上下两图共用时间轴。上图为环境温度，下图为实测电压漂移。仅按漂移规格判定。",
                    "Both plots share the elapsed-time axis. The upper trace is temperature and the lower trace is voltage drift. Only drift is evaluated.",
                ),
                10,
                before=5,
            )

    def appendix(self):
        t, data = self.t, self.data
        self.heading(
            t("附录", "APPENDIX"), t("超规格明细与清洗日志", "Exceptions and cleaning log")
        )
        self.sub(t("超规格点", "Out-of-spec readings"), 8)
        names = {s.key: s.name(self.lang) for s in data.limits}
        if data.failures:
            self.table(
                t(
                    ["参数", "样品编号", "实测", "越界限值", "来源文件", "工作表", "行"],
                    ["Parameter", "Sample ID", "Reading", "Limit", "Source file", "Sheet", "Row"],
                ),
                [
                    [
                        names[p.spec_id],
                        p.sample_id or "—",
                        num(p.value) + " " + p.unit,
                        ("< " + num(p.lsl) if p.value < p.lsl else "> " + num(p.usl)),
                        p.source_file,
                        p.sheet or "—",
                        p.source_row,
                    ]
                    for p in data.failures
                ],
                [31, 23, 26, 20, 40, 21, 13],
                8.8,
                22,
                (0, 4),
            )
        else:
            self.para(t("无超规格记录。", "No out-of-spec readings."))
        self.sub(t("清洗记录", "Cleaning by source"))
        keys = ["blank_rows", "duplicates", "conversions", "missing", "invalid", "retained"]
        entries = [
            [log.source_file, log.sheet or "—", *[getattr(log, k) for k in keys]]
            for log in data.logs
        ]
        entries.append([t("合计", "Total"), "", *[data.total(k) for k in keys]])
        self.table(
            t(
                ["来源文件", "工作表", "空行", "重复", "换算", "缺失", "无效", "保留"],
                ["Source file", "Sheet", "Blank", "Dupl.", "Conv.", "Missing", "Invalid", "Kept"],
            ),
            entries,
            [43, 24, 16, 16, 18, 20, 18, 19],
            9,
            22,
        )
        self.note(
            t("追溯说明", "Traceability"),
            t(
                "行号从原始文件的第 1 行起算，包含仪器元信息与空行。重复行仅在同一数据表内去除。换算按数值字段计数，保留按测量点计数。",
                "Rows count from 1 in each file or sheet, including metadata and blanks. "
                "Duplicates are removed within each table. Conversions count numeric fields. Kept counts measurements.",
            ),
        )
        self.para(
            t(
                "缺失与解析错误详见 cleaned/parse_issues.csv。完整数据及原始行号详见 cleaned/cleaned_data.xlsx。",
                "See cleaned/parse_issues.csv for missing and invalid values and cleaned/cleaned_data.xlsx for all retained rows.",
            ),
            9.5,
            before=8,
        )

    def save(self, path):
        self.cover()
        self.method()
        self.distributions()
        self.curves()
        self.appendix()
        self.doc.save(path)
