"""Build local sales assets from the sample CLI run. Run as python -m scripts.build_sales."""

import csv
import json
import shutil
import subprocess
from html import escape
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory

import openpyxl

from scripts.browser import chrome
from scripts.make_samples import generate
from testreport.analysis import analyze
from testreport.pipeline import convert_pdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
SALES = ROOT / "sales"
SHOTS = SALES / "screenshots"
TEMPLATES = Path(__file__).parent / "sales_templates"


def page_png(pdf, page, target, dpi=160):
    subprocess.run(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-r",
            str(dpi),
            "-singlefile",
            "-png",
            str(pdf),
            str(target.with_suffix("")),
        ],
        check=True,
    )


def render(browser, temp, template, target, width, height, **values):
    page = temp / (target.stem + ".html")
    html = Template((TEMPLATES / (template + ".html")).read_text(encoding="utf-8")).substitute(
        values
    )
    page.write_text(html, encoding="utf-8")
    browser.render(page, target, width, height)


def waveform():
    # A small sparkline using the same synthetic temperature measurements as the report.
    with (OUT / "cleaned/cleaned_data.csv").open(encoding="utf-8-sig") as f:
        values = [float(p["temperature_c"]) for p in csv.DictReader(f) if p["parameter"] == "drift"]
    line = " ".join(
        f"{5 + 150 * i / (len(values) - 1):.2f},{72 - (x + 20) * 0.54:.2f}"
        for i, x in enumerate(values)
    )
    return f'''<svg viewBox="0 0 160 100" aria-hidden="true">
    <path d="M5 24H155 M5 48H155 M5 72H155" stroke="#3d6277" stroke-dasharray="3 3"/>
    <polyline fill="none" points="{line}" stroke="#70e8ce" stroke-width="2.5" stroke-linejoin="round"/>
    </svg>'''


def service_sheet(browser, temp):
    # Restricted one-page Markdown layout. All client copy, including prices, lives in the .md.
    raw = (SALES / "service_sheet_zh.md").read_text(encoding="utf-8")
    lines = [escape(line.strip()) for line in raw.splitlines() if line.strip()]
    intro, *chapters = "\n".join(lines).split("\n## ")
    title, audience, subtitle = intro.splitlines()
    actions, terms, inputs, privacy = chapters
    actions_title, *items = actions.splitlines()
    actions = []
    for item in items:
        _, label, detail = item.split("**")
        actions.append(f"<div><b>{label}</b><p>{detail.strip()}</p></div>")
    plans_top, *plans = terms.split("\n### ")
    plans_title, cycle = plans_top.splitlines()

    def bullets(lines):
        return "".join(f"<li>{line.removeprefix('- ')}</li>" for line in lines)

    cards = []
    for i, plan in enumerate(plans):
        name, deadline, *benefits = plan.splitlines()
        label, price = name.split(" · ")
        cls = ' class="plus"' if i else ""
        cards.append(
            f"<article{cls}><h3>{label}<strong>{price}</strong></h3><p>{deadline}</p>"
            f"<ul>{bullets(benefits)}</ul></article>"
        )
    inputs_title, *materials = inputs.splitlines()
    privacy_title, note, sample, contact = privacy.splitlines()
    _, tag, example = sample.split("**")
    pdf = SALES / "service_sheet_zh.pdf"
    render(
        browser,
        temp,
        "sheet",
        pdf,
        794,
        1123,
        title=title.removeprefix("# "),
        audience=audience,
        intro=subtitle,
        waveform=waveform(),
        actions_title=actions_title,
        actions="".join(actions),
        plans_title=plans_title,
        terms=cycle,
        plans="".join(cards),
        inputs_title=inputs_title,
        inputs=bullets(materials),
        privacy_title=privacy_title,
        privacy=note,
        tag=tag,
        example=example,
        contact=contact,
    )
    body = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
    if len([p for p in body.split("\f") if p.strip()]) != 1 or "待填写" not in body:
        raise RuntimeError("请检查服务单页的长度和联系方式")
    page_png(pdf, 1, pdf.with_suffix(".png"), 180)


def raw_table(browser, temp, path, target):
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            data = list(csv.reader(f))[:27]
        kind, header = "CSV", 5
    else:
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheet = book.worksheets[0]
        data = [
            [str(x) if x is not None else "" for x in row]
            for row in sheet.iter_rows(max_row=27, values_only=True)
        ]
        kind, header = "Excel  ·  " + sheet.title, 4
        book.close()
    rows = []
    for i, row in enumerate(data, 1):
        cells = (row + [""] * 3)[:3]
        style = ""
        if i == header:
            style = "head"
        elif not any(cells):
            style = "blank"
        elif i > header and row == data[i - 2]:
            style = "duplicate"
        elif i > header and cells[2] in ["", "N/A", "ERR:OVR"]:
            style = "error"
        content = "".join(f"<td>{escape(v)}</td>" for v in cells)
        if i == 1 and path.suffix == ".xlsx":
            content = f'<td colspan="3">{escape(cells[0])}</td>'
        rows.append(f'<tr class="{style}"><th>{i}</th>{content}</tr>')
    render(browser, temp, "raw", target, 960, 1358, name=path.name, kind=kind, rows="".join(rows))


def main():
    with (OUT / "summary.json").open(encoding="utf-8") as f:
        data = json.load(f)
    # Recompute the synthetic run ID before putting any deliverable in the sales directory.
    with TemporaryDirectory(prefix="tr-verify-") as tmp:
        root = Path(tmp)
        generate(root)
        expected = analyze(root / "sample_inputs", root / "specs/spec_limits.yaml")
    if data != expected.json_data() or not all(
        (OUT / lang / f"report_{lang}.pdf").is_file() for lang in ("zh", "en")
    ):
        raise RuntimeError("请先运行 ./run_demo.sh 并确保 LibreOffice 可用")
    SHOTS.mkdir(exist_ok=True)
    for lang in ("zh", "en"):
        target = SALES / "sample_reports" / lang
        target.mkdir(parents=True, exist_ok=True)
        for ext in ("docx", "xlsx", "pdf"):
            report = OUT / lang / f"report_{lang}.{ext}"
            shutil.copyfile(report, target / report.name)
    with TemporaryDirectory(prefix="tr-sales-") as tmp:
        temp = Path(tmp)
        for number in (1, 3, 5, 6):
            page_png(OUT / "zh/report_zh.pdf", number, SHOTS / f"after_report_page{number}.png")
        excel = convert_pdf(OUT / "zh/report_zh.xlsx", temp)
        if not excel:
            raise RuntimeError("Excel 预览转换失败")
        for n, label in [(1, "summary"), (3, "charts"), (5, "curves")]:
            page_png(excel, n, SHOTS / f"after_excel_{label}.png")
        with chrome() as browser:
            service_sheet(browser, temp)
            raw = SHOTS / "before_raw_csv.png"
            raw_table(browser, temp, ROOT / "sample_inputs/01_resistance.csv", raw)
            raw_table(
                browser, temp, ROOT / "sample_inputs/05_batch.xlsx", SHOTS / "before_raw_excel.png"
            )
            render(
                browser,
                temp,
                "compare",
                SHOTS / "before_after.png",
                1800,
                1440,
                raw=raw.as_uri(),
                report=(SHOTS / "after_report_page1.png").as_uri(),
            )
    print(f"销售样例已生成  {SALES}")


if __name__ == "__main__":
    main()
