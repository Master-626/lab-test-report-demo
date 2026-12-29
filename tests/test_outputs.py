import csv
import json
import shutil
import subprocess
import sys
from io import BytesIO
from zipfile import ZipFile

import openpyxl
import pytest
from conftest import INPUT, ROOT, SPEC
from docx import Document
from PIL import Image
from streamlit.testing.v1 import AppTest

from testreport import pipeline


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_cli_deliverables(demo, result):
    manifest = json.loads((demo / "manifest.json").read_text())
    assert manifest["languages"] == ["zh", "en"]
    assert all((demo / p).stat().st_size > 0 for p in manifest["files"])
    assert json.loads((demo / "summary.json").read_text()) == result.json_data()
    summaries = read_csv(demo / "summary.csv")
    assert len(summaries) == 5
    assert float(summaries[0]["cpk"]) == pytest.approx(1.05322933)
    assert len(read_csv(demo / "out_of_spec.csv")) == 7
    folder = demo / "cleaned"
    assert len(read_csv(folder / "cleaned_data.csv")) == 608
    assert len(read_csv(folder / "cleaning_log.csv")) == 6
    assert len(read_csv(folder / "parse_issues.csv")) == 18
    book = openpyxl.load_workbook(folder / "cleaned_data.xlsx", read_only=True)
    assert book.sheetnames == ["cleaned_data", "cleaning_log", "parse_issues"]
    assert book["cleaned_data"].max_row == 609
    assert book["parse_issues"].max_row == 19
    book.close()


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_reopen_word_excel_and_figures(demo, lang):
    base = demo / lang / f"report_{lang}"
    doc = Document(base.with_suffix(".docx"))
    assert len(doc.inline_shapes) == 6
    assert len(doc.tables) == 8
    assert doc.tables[0].cell(0, 0).paragraphs[1].text == "FAIL"
    assert doc.tables[1].rows[2].cells[-1].text == "PASS"
    assert doc.tables[-2].cell(7, 5).text == "Lot-B-R"
    assert "Cpk" in " ".join(p.text for p in doc.paragraphs)
    book = openpyxl.load_workbook(base.with_suffix(".xlsx"), data_only=True)
    assert book.sheetnames[0] == "Summary"
    summary, failures, figures, cleaned, logs, issues = book.worksheets
    assert summary["A4"].value == "FAIL" and summary["D4"].value == pytest.approx(562 / 569)
    assert summary["L8"].value == "PASS" and summary["L7"].value == "FAIL"
    assert len(summary.conditional_formatting) > 0
    assert len(figures._images) == 6
    assert (failures.max_row, cleaned.max_row, logs.max_row, issues.max_row) == (8, 609, 7, 19)
    assert failures["A8"].value == "05_batch.xlsx" and failures["C8"].value == 33
    assert cleaned.auto_filter.ref and cleaned.freeze_panes
    book.close()
    images = list((demo / "charts" / lang).glob("*.png"))
    assert len(images) == 6
    for png in images:
        with Image.open(png) as image:
            assert image.width > 1400 and image.height > 700
            image.verify()


@pytest.mark.skipif(not shutil.which("soffice"), reason="requires LibreOffice")
@pytest.mark.parametrize(
    ("lang", "title"), [("zh", "电子参数测试报告"), ("en", "Electricaltestreport")]
)
def test_pdf_text_and_pages(demo, lang, title):
    path = demo / lang / f"report_{lang}.pdf"
    assert path.read_bytes().startswith(b"%PDF")
    if shutil.which("pdftotext"):
        pdf = subprocess.check_output(["pdftotext", str(path), "-"], text=True)
        assert title in "".join(pdf.split())
        assert "Lot-B-R" in pdf
        assert len([page for page in pdf.split("\f") if page.strip()]) == 6
        assert "\ufffd" not in pdf


def test_pdf_optional_and_fresh_run(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline.shutil, "which", lambda _: None)
    output = tmp_path / "report"
    output.mkdir()
    (output / "keep.txt").write_text("untouched")
    path = tmp_path / "one.csv"
    path.write_text("Sample ID,电阻(kΩ)\n=1+1,10\n")
    with pytest.warns(UserWarning, match="soffice"):
        data = pipeline.run(path, SPEC.with_suffix(".xlsx"), output, ["en"])
    assert data.overall["status"] == "PASS"
    book = openpyxl.load_workbook(output / "cleaned" / "cleaned_data.xlsx")
    assert book["cleaned_data"]["D2"].data_type == "s"
    assert read_csv(output / "cleaned" / "cleaned_data.csv")[0]["sample_id"] == "'=1+1"
    assert not read_csv(output / "out_of_spec.csv")
    assert not (output / "en" / "report_en.pdf").exists()
    assert (output / "en" / "report_en.docx").exists()
    assert not (output / "zh").exists()
    (output / "en" / "report_en.pdf").write_bytes(b"outdated")
    with pytest.warns(UserWarning, match="soffice"):
        pipeline.run(INPUT / "02_capacitance.csv", SPEC, output, ["en"])
    assert not (output / "en" / "report_en.pdf").exists()
    assert not (output / "charts" / "en" / "resistance_trend.png").exists()
    assert (output / "keep.txt").read_text() == "untouched"


def test_cli_rejects_bad_language(tmp_path):
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "testreport",
            "run",
            "--input",
            str(INPUT),
            "--spec",
            str(SPEC),
            "--out",
            str(tmp_path),
            "--lang",
            "de",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2 and "zh,en" in proc.stderr


def test_streamlit_upload_and_download():
    import app

    assert callable(app.main)
    view = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    assert not view.exception
    view.radio[0].set_value("上传 CSV / Excel").run()
    assert view.button[0].disabled
    upload, limits = view.get("file_uploader")
    upload.upload("cap.csv", (INPUT / "02_capacitance.csv").read_bytes(), "text/csv")
    upload.upload("batch.xlsx", (INPUT / "05_batch.xlsx").read_bytes())
    limits.upload("spec.xlsx", SPEC.with_suffix(".xlsx").read_bytes())
    view.radio[1].set_value("English").run()
    assert not view.button[0].disabled
    view.button[0].click().run()
    assert not view.exception and not view.error
    assert view.metric[0].value == "FAIL"
    assert view.metric[2].value == "191"
    assert len(view.get("download_button")) == 2
    with ZipFile(BytesIO(view.session_state["bundle"][2])) as archive:
        assert archive.testzip() is None
        assert "en/report_en.docx" in archive.namelist()
        assert "en/report_en.xlsx" in archive.namelist()
        assert "cleaned/cleaned_data.csv" in archive.namelist()
        assert "zh/report_zh.docx" not in archive.namelist()
        assert json.loads(archive.read("summary.json"))["overall"]["failed"] == 1
    view.radio[1].set_value("中文").run()
    assert "bundle" not in view.session_state


def test_bad_data_preserves_last_delivery(tmp_path):
    source = tmp_path / "broken.csv"
    source.write_text("ID,电阻(Ω)\n1,N/A\n")
    output = tmp_path / "previous"
    output.mkdir()
    saved = output / "summary.json"
    saved.write_text("original")
    with pytest.raises(ValueError):
        pipeline.run(source, SPEC, output, ["zh"])
    assert saved.read_text() == "original"


def test_sales_package_is_complete(result):
    sales = ROOT / "sales"
    for lang in ["zh", "en"]:
        base = sales / "sample_reports" / lang / f"report_{lang}"
        doc = Document(base.with_suffix(".docx"))
        assert result.run_id in doc.sections[0].header.paragraphs[0].text
        book = openpyxl.load_workbook(base.with_suffix(".xlsx"), read_only=True)
        assert result.run_id in book["Summary"]["A1"].value
        book.close()
        assert base.with_suffix(".pdf").read_bytes().startswith(b"%PDF")
    for name in (
        "before_raw_csv",
        "before_raw_excel",
        "before_after",
        "after_report_page1",
        "after_excel_summary",
        "after_excel_charts",
    ):
        with Image.open(sales / "screenshots" / (name + ".png")) as shot:
            assert shot.width >= 900
            shot.verify()
    with Image.open(sales / "service_sheet_zh.png") as image:
        assert image.height > image.width > 1400
    if shutil.which("pdftotext"):
        pdf = sales / "service_sheet_zh.pdf"
        content = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
        assert len([page for page in content.split("\f") if page.strip()]) == 1
        for phrase in ("¥399", "¥699", "24小时", "2-3个工作日", "[联系方式：微信/邮箱待填写]"):
            assert phrase in "".join(content.split())
