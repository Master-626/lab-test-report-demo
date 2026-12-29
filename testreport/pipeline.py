"""Local, staged report generation. Only publish completed artifacts."""

import csv
import json
import shutil
import subprocess
import warnings
from dataclasses import asdict, fields
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

import yaml
from openpyxl.utils.exceptions import InvalidFileException

from .analysis import analyze
from .charts import draw_charts
from .cleaning import Issue, Log, Point
from .excel import write_excel
from .word import Report

INPUT_ERRORS = (
    OSError,
    ValueError,
    RuntimeError,
    BadZipFile,
    InvalidFileException,
    yaml.YAMLError,
    csv.Error,
)


def _safe_csv(value):
    # Protect spreadsheet users from formula-like text in filenames, IDs and rejects.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _csv(path, records, keys):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(keys)
        for row in records:
            writer.writerow([_safe_csv(row[key]) for key in keys])


def write_tables(data, out):
    folder = out / "cleaned"
    folder.mkdir()
    for path, cls, rows in [
        (folder / "cleaned_data.csv", Point, data.points),
        (folder / "cleaning_log.csv", Log, data.logs),
        (folder / "parse_issues.csv", Issue, data.issues),
        (out / "out_of_spec.csv", Point, data.failures),
    ]:
        _csv(path, map(asdict, rows), [f.name for f in fields(cls)])
    _csv(out / "summary.csv", data.summary, list(data.summary[0]))
    (out / "summary.json").write_text(
        json.dumps(data.json_data(), indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    write_excel(folder / "cleaned_data.xlsx", data)


def convert_pdf(document, destination):
    """Each conversion gets its own LibreOffice profile even during concurrent GUI runs."""
    executable = shutil.which("soffice")
    if not executable:
        warnings.warn("未找到 soffice，已跳过 PDF。可安装 LibreOffice 后重试。", stacklevel=2)
        return None
    document = Path(document).resolve()
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    pdf = destination / (document.stem + ".pdf")
    with TemporaryDirectory(prefix="tr-office-") as profile:
        command = [
            executable,
            f"-env:UserInstallation={Path(profile).as_uri()}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(destination),
            str(document),
        ]
        try:
            proc = subprocess.run(command, timeout=120, capture_output=True, text=True, check=True)
        except (OSError, subprocess.SubprocessError) as e:
            warnings.warn(f"LibreOffice 转换失败，跳过 PDF。{e}", stacklevel=2)
            return None
        if not pdf.is_file() or not pdf.stat().st_size:
            warnings.warn(f"未生成 PDF。{proc.stdout} {proc.stderr}", stacklevel=2)
            return None
    return pdf


def run(input_path, spec_path, out, languages=("zh", "en")):
    langs = tuple(dict.fromkeys(languages))
    if not langs or set(langs) - {"zh", "en"}:
        raise ValueError("语言应为 zh、en 或 zh,en")
    out = Path(out)
    if Path(input_path).resolve() == out.resolve():
        raise ValueError("输入和输出请使用不同目录")
    data = analyze(input_path, spec_path)
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".testreport-", dir=out) as temp:
        stage = Path(temp)
        write_tables(data, stage)
        for lang in langs:
            folder = stage / lang
            folder.mkdir()
            charts = draw_charts(data, stage / "charts" / lang, lang)
            document = folder / f"report_{lang}.docx"
            Report(data, charts, lang).save(document)
            write_excel(document.with_suffix(".xlsx"), data, lang, charts)
            convert_pdf(document, folder)

        # Track generated files to retire stale charts/PDFs on a rerun. Do not
        # use arbitrary paths from a pre-existing manifest as deletion targets.
        paths = sorted(p.relative_to(stage) for p in stage.rglob("*") if p.is_file())
        manifest = {
            "run_id": data.run_id,
            "languages": langs,
            "files": [p.as_posix() for p in paths],
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        if (out / "manifest.json").is_file():
            for lang in ("zh", "en"):
                charts = [
                    "resistance_trend",
                    "resistance_histogram",
                    "capacitance_trend",
                    "capacitance_histogram",
                    "gain_sweep",
                    "temperature_cycle",
                ]
                prior = [Path("charts", lang, name + ".png") for name in charts]
                prior += [Path(lang, f"report_{lang}.{ext}") for ext in ("docx", "xlsx", "pdf")]
                for rel in prior:
                    old = out / rel
                    if (
                        rel not in paths
                        and old.is_file()
                        and old.resolve().is_relative_to(out.resolve())
                    ):
                        old.unlink()
        for rel in [*paths, Path("manifest.json")]:
            target = out / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            (stage / rel).replace(target)
    return data
