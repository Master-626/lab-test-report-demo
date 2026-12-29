"""One validated limit model shared by YAML, Excel and all report formats."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import openpyxl
import yaml

from .units import MEASUREMENTS, UNITS, field_key, unit_name


@dataclass(frozen=True)
class Limit:
    parameter: str
    unit: str
    lsl: float
    usl: float
    target: float
    name_zh: str
    name_en: str
    min_hz: float | None = None
    max_hz: float | None = None

    @property
    def key(self):
        if self.min_hz is None:
            return self.parameter
        low, high = (str(f).removesuffix(".0") for f in (self.min_hz, self.max_hz))
        return f"{self.parameter}_{low}_{high}Hz"

    def name(self, lang):
        return self.name_zh if lang == "zh" else self.name_en

    def applies(self, freq):
        return self.min_hz is None or self.min_hz <= freq <= self.max_hz

    def verdict(self, value):
        return "PASS" if self.lsl <= value <= self.usl else "FAIL"


def _as_limit(row):
    record = {str(k).strip().lower(): v for k, v in row.items() if v is not None and v != ""}
    param = field_key(record["parameter"])
    unit = unit_name(record["unit"])
    if param not in MEASUREMENTS or UNITS[unit][0] != param:
        raise ValueError("参数或单位无效")
    lsl, usl, target = (float(record[k]) for k in ("lsl", "usl", "target"))
    if not all(map(isfinite, (lsl, usl, target))) or lsl >= usl or not lsl <= target <= usl:
        raise ValueError("需 LSL < USL，目标须在上下限内")
    low = high = None
    if "min_hz" in record or "max_hz" in record:
        low, high = float(record["min_hz"]), float(record["max_hz"])
        if param != "gain" or not (0 < low < high and isfinite(high)):
            raise ValueError("仅增益可指定频段，需 0 < min_hz < max_hz")
    default = {"resistance": "电阻", "capacitance": "电容", "gain": "增益", "drift": "电压漂移"}
    return Limit(
        param,
        unit,
        lsl,
        usl,
        target,
        str(record.get("name_zh", default[param])),
        str(record.get("name_en", param.capitalize())),
        low,
        high,
    )


def load_limits(path):
    path = Path(path)
    if path.suffix.lower() == ".xlsx":
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            rows = book.worksheets[0].values
            keys = next(rows, ())
            records = [dict(zip(keys, row)) for row in rows if any(x is not None for x in row)]
        finally:
            book.close()
    elif path.suffix.lower() in (".yaml", ".yml"):
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
        records = data.get("limits") if isinstance(data, dict) else data
    else:
        raise ValueError("规格文件应为 YAML 或 XLSX")
    if not isinstance(records, list) or not records:
        raise ValueError("缺少规格列表 limits")
    limits = []
    for i, row in enumerate(records, 1):
        try:
            limit = _as_limit(row)
            for other in limits:
                if limit.parameter != other.parameter:
                    continue
                if limit.unit != other.unit:
                    raise ValueError("同一参数应使用相同规格单位")
                if (
                    limit.min_hz is None
                    or other.min_hz is None
                    or limit.min_hz <= other.max_hz
                    and other.min_hz <= limit.max_hz
                ):
                    raise ValueError("规格重复或频段重叠")
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
            raise ValueError(f"第 {i} 条规格无效：{exc}") from exc
        limits.append(limit)
    return limits
