"""Header recognition and dimensionally checked SI conversions."""

import math
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

# SI prefix case is significant, particularly M vs m.
UNITS = {
    "Ω": ("resistance", 0),
    "kΩ": ("resistance", 3),
    "MΩ": ("resistance", 6),
    "mΩ": ("resistance", -3),
    "F": ("capacitance", 0),
    "pF": ("capacitance", -12),
    "nF": ("capacitance", -9),
    "uF": ("capacitance", -6),
    "V": ("drift", 0),
    "mV": ("drift", -3),
    "uV": ("drift", -6),
    "°C": ("temperature", 0),
    "dB": ("gain", 0),
    "Hz": ("frequency", 0),
    "kHz": ("frequency", 3),
    "MHz": ("frequency", 6),
    "s": ("time", 0),
    "min": ("time", 0),
    "h": ("time", 0),
}
TIME_SECONDS = {"s": 1, "min": 60, "h": 3600}
DEFAULTS = {
    "resistance": "Ω",
    "capacitance": "nF",
    "gain": "dB",
    "drift": "mV",
    "temperature": "°C",
    "frequency": "Hz",
    "time": "min",
}
MEASUREMENTS = ("resistance", "capacitance", "gain", "drift")
ALIASES = {
    "sample_id": (
        "id",
        "sample",
        "sampleid",
        "testid",
        "sampleindex",
        "pointid",
        "no",
        "sn",
        "index",
        "样本号",
        "样本编号",
        "样品编号",
        "样品id",
        "样品号",
        "序号",
        "编号",
        "序列号",
    ),
    "resistance": (
        "r",
        "res",
        "resistance",
        "resistancevalue",
        "电阻",
        "电阻值",
        "阻值",
        "直流电阻",
    ),
    "capacitance": ("c", "cap", "capacitance", "capacitancevalue", "电容", "电容值", "容值"),
    "gain": ("gain", "增益", "放大器增益", "voltagegain", "amplifiergain"),
    "frequency": ("frequency", "freq", "f", "频率", "频点"),
    "temperature": ("temperature", "temp", "温度", "环境温度"),
    "time": ("t", "time", "elapsed", "elapsedtime", "时间", "时长", "时间戳"),
    "drift": (
        "drift",
        "voltagedrift",
        "offset",
        "voltage",
        "vout",
        "漂移",
        "漂移量",
        "电压漂移",
        "电压",
        "参数漂移",
        "电压偏移",
    ),
}
LABELS = {
    a + b: key
    for key, names in ALIASES.items()
    for a in names
    for b in ("", *names)
    if not b or a.isascii() != b.isascii()
}
NUMBER = re.compile(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(.*)")
NULLS = {"", "n/a", "na", "nan", "null", "--", "-", "#n/a", "none"}


def normalized(value):
    return unicodedata.normalize("NFKC", str(value)).strip().replace("−", "-").replace("μ", "u")


def unit_name(text):
    unit = re.sub(r"\s+", "", normalized(text))
    unit = re.sub(r"(?i)ohms?|欧姆|欧|ω", "Ω", unit).replace("KΩ", "kΩ")
    spelling = {
        "sec": "s",
        "秒": "s",
        "分钟": "min",
        "分": "min",
        "小时": "h",
        "°c": "°C",
        "摄氏度": "°C",
        "c": "°C",
    }
    if unit in UNITS:
        return unit
    if unit.lower() in spelling:
        return spelling[unit.lower()]
    # Do not silently turn milli-Hertz into mega-Hertz or MV into mV.
    common = {
        "f": "F",
        "pf": "pF",
        "nf": "nF",
        "uf": "uF",
        "v": "V",
        "mv": "mV",
        "uv": "uV",
        "hz": "Hz",
        "khz": "kHz",
        "Khz": "kHz",
        "KHz": "kHz",
        "Mhz": "MHz",
        "MHz": "MHz",
        "MHZ": "MHz",
        "db": "dB",
        "DB": "dB",
        "Hz": "Hz",
    }
    if unit in common:
        return common[unit]
    raise ValueError(f"未知单位 {text!r}")


def parse_value(value, default_unit, to_unit):
    """Return (value in requested units, did numerical conversion occur?)."""
    text = normalized(value)
    if text.lower() in NULLS:
        raise ValueError("missing")
    match = NUMBER.fullmatch(text)
    if not match:
        raise ValueError("invalid number")
    src = unit_name(match[2] or default_unit)
    dest = unit_name(to_unit)
    family, exponent = UNITS[src]
    if family != UNITS[dest][0]:
        raise ValueError(f"单位不匹配 {src} → {dest}")
    # Convert before rounding to float so inclusive limits survive unit changes.
    x = Decimal(match[1])
    if not -320 <= x.adjusted() <= 308:
        raise ValueError("out of numeric range")
    if family == "time":
        x = x * TIME_SECONDS[src] / TIME_SECONDS[dest]
    else:
        x = x.scaleb(exponent - UNITS[dest][1])
    if not math.isfinite(float(x)):
        raise ValueError("out of numeric range")
    return float(x), src != dest


def field_key(name):
    key = re.sub(r"[\s_./:()\[\]#-]+", "", normalized(name)).lower()
    return LABELS.get(key)


@dataclass(frozen=True)
class Column:
    index: int
    unit: str = ""


def map_headers(row):
    result = {}
    for i, raw in enumerate(row):
        text = normalized(raw)
        key = field_key(text)
        suffix = ""
        if not key:
            # Match a unit suffix only when the prefix itself is a known label.
            match = re.fullmatch(r"(.+?)\s*[\[(]([^\[\]()]+)[\])]", text)
            if not match:
                match = re.fullmatch(r"(.+?)[\s_/]+([^\s/]+)", text)
            if not match:
                continue
            key = field_key(match[1])
            if not key:
                continue
            suffix = match[2]
        if key in result:
            raise ValueError(f"表头字段重复 {key}")
        unit = unit_name(suffix) if suffix else ""
        if unit and UNITS[unit][0] != key:
            raise ValueError(f"表头单位与字段不匹配 {text}")
        result[key] = Column(i, unit)
    return result
