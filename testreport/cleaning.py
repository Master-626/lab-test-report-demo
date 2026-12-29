"""Read the original physical lines, normalize units and retain an audit trail."""

import csv
import io
from dataclasses import dataclass
from itertools import chain, islice
from pathlib import Path

import openpyxl

from .units import DEFAULTS, MEASUREMENTS, NULLS, map_headers, normalized, parse_value


@dataclass
class Log:
    source_file: str
    sheet: str
    header_row: int = 0
    metadata_rows: int = 0
    blank_rows: int = 0
    duplicates: int = 0
    conversions: int = 0
    missing: int = 0
    invalid: int = 0
    retained: int = 0
    unrated: int = 0


@dataclass
class Issue:
    source_file: str
    sheet: str
    source_row: int
    field: str
    raw: str
    reason: str


@dataclass
class Point:
    source_file: str
    sheet: str
    source_row: int
    sample_id: str
    parameter: str
    value: float
    unit: str
    frequency_hz: float | None
    time_min: float | None
    temperature_c: float | None
    spec_id: str | None
    lsl: float | None
    usl: float | None
    target: float | None
    status: str


def inputs(path, spec=None):
    path = Path(path)
    candidates = [path] if path.is_file() else sorted(path.iterdir())
    files = [
        p
        for p in candidates
        if p.is_file()
        and not p.name.startswith(("~$", "."))
        and p.suffix.lower() in (".csv", ".xlsx")
        and (spec is None or p.resolve() != Path(spec).resolve())
    ]
    if not files:
        raise ValueError("未找到 CSV 或 XLSX 数据")
    return files


def csv_rows(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gb18030")
    # Banner rows need not have the same number of fields as data.
    lines = text.splitlines()[:60]
    delim = max([",", ";", "\t"], key=lambda d: sum(line.count(d) for line in lines))
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delim)
    start = 1
    for row in reader:
        yield start, row
        start = reader.line_num + 1


def _blank(value):
    return "" if value is None else str(value).strip()


def _cell(row, col):
    return row[col.index] if col.index < len(row) else ""


def _header(rows, log):
    # A merged title can itself say "Resistance". Prefer a row that also
    # identifies the sample, an axis, or another parameter. Keep support for
    # simple single-column instruments with no sample IDs.
    preview = []
    candidate = None
    last_error = ""
    for number, raw in islice(rows, 60):
        preview.append((number, raw))
        if number > 60:
            break
        try:
            columns = map_headers(raw)
        except ValueError as error:
            last_error = str(error)
            continue
        measured = columns.keys() & set(MEASUREMENTS)
        if not measured:
            continue
        rank = (len(columns) > 1, any(columns[k].unit for k in measured))
        if candidate is None or rank > candidate[0]:
            candidate = rank, len(preview) - 1, columns
        if len(columns) > 1:
            break
    if candidate is None:
        raise ValueError(f"前 60 行未识别测量表头。{last_error}")
    _, index, columns = candidate
    log.header_row = preview[index][0]
    log.metadata_rows = sum(any(_blank(v) for v in row) for _, row in preview[:index])
    log.blank_rows = index - log.metadata_rows
    return columns, chain(preview[index + 1 :], rows)


def _clean_sheet(rows, log, limits, points, issues):
    columns, rows = _header(rows, log)
    fields = [p for p in MEASUREMENTS if p in columns]
    required = {"gain": ["frequency"], "drift": ["time", "temperature"]}
    groups = {}
    for field in fields:
        groups[field] = [s for s in limits if s.parameter == field]
        if not groups[field]:
            raise ValueError(f"缺少 {field} 规格")
        for axis in required.get(field, []):
            if axis not in columns:
                raise ValueError(f"{field} 缺少 {axis} 列")
    seen = set()
    identifiers = [columns[k] for k in ("sample_id", "time", "frequency") if k in columns]
    start = len(points)
    for number, raw in rows:
        row = tuple(_blank(v) for v in raw)
        if not any(row):
            log.blank_rows += 1
            continue
        # A repeated reading alone does not prove a duplicate measurement.
        if any(_cell(row, col).lower() not in NULLS for col in identifiers):
            if row in seen:
                log.duplicates += 1
                continue
            seen.add(row)
        sample_id = _cell(row, columns["sample_id"]) if "sample_id" in columns else ""
        for field in fields:
            group = groups[field]
            unit = group[0].unit
            observed = {}
            for key in [field, *required.get(field, [])]:
                col = columns[key]
                text = _cell(row, col)
                dest = unit if key == field else DEFAULTS[key]
                try:
                    value, changed = parse_value(text, col.unit or dest, dest)
                    if key == "frequency" and value <= 0:
                        raise ValueError("non-positive frequency")
                    observed[key] = value
                    log.conversions += int(changed)
                except ValueError as exc:
                    if normalized(text).lower() in NULLS:
                        log.missing += 1
                    else:
                        log.invalid += 1
                    issues.append(Issue(log.source_file, log.sheet, number, key, text, str(exc)))
                    break
            else:
                freq, value = observed.get("frequency"), observed[field]
                rule = next((s for s in group if s.applies(freq)), None)
                status = rule.verdict(value) if rule else "UNRATED"
                points.append(
                    Point(
                        log.source_file,
                        log.sheet,
                        number,
                        sample_id,
                        field,
                        value,
                        unit,
                        freq,
                        observed.get("time"),
                        observed.get("temperature"),
                        rule.key if rule else None,
                        rule.lsl if rule else None,
                        rule.usl if rule else None,
                        rule.target if rule else None,
                        status,
                    )
                )
                log.retained += 1
                log.unrated += int(rule is None)
    empty = set(fields) - {p.parameter for p in points[start:]}
    if empty:
        raise ValueError(f"{', '.join(sorted(empty))} 未保留任何有效测量值")


def clean(files, limits):
    points, logs, issues = [], [], []

    def visit(path, sheet, rows):
        log = Log(path.name, sheet)
        try:
            _clean_sheet(rows, log, limits, points, issues)
        except ValueError as error:
            raise ValueError(f"{path.name} {sheet}：{error}") from error
        logs.append(log)

    for path in files:
        if path.suffix.lower() == ".csv":
            visit(path, "", csv_rows(path))
        else:
            book = openpyxl.load_workbook(path, read_only=True, data_only=True)
            try:
                for sheet in book.worksheets:
                    visit(path, sheet.title, enumerate(sheet.values, start=1))
            finally:
                book.close()
    return points, logs, issues
