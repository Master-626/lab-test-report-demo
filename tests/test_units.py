import pytest

from testreport.units import Column, map_headers, parse_value


@pytest.mark.parametrize(
    ("reading", "default", "dest", "value", "converted"),
    [
        ("10 kΩ", "Ω", "Ω", 10000, True),
        ("0.0101 MΩ", "Ω", "Ω", 10100, True),
        ("9.9KOhm", "Ω", "Ω", 9900, True),
        ("12 mΩ", "Ω", "Ω", 0.012, True),
        ("100 nF", "pF", "nF", 100, False),
        ("0.1 µF", "nF", "nF", 100, True),
        ("0.1μF", "nF", "pF", 100000, True),
        ("100000 pF", "uF", "nF", 100, True),
        ("−2.1e-3 V", "mV", "mV", -2.1, True),
        ("-9.5 mV", "V", "V", -0.0095, True),
        ("-20 ℃", "°C", "°C", -20, False),
        ("25°C", "°C", "℃", 25, False),
        ("1.2 MHz", "Hz", "Hz", 1200000, True),
        ("180 s", "min", "min", 3, True),
        (1.25, "h", "min", 75, True),
        (10, "kΩ", "Ω", 10000, True),
    ],
)
def test_conversion(reading, default, dest, value, converted):
    got, changed = parse_value(reading, default, dest)
    assert got == pytest.approx(value)
    assert changed == converted


@pytest.mark.parametrize("bad", [None, "N/A", "", "ERR:OVR", "12 V", "12foo", "nan", "1e9999"])
def test_invalid_values_are_not_zero(bad):
    with pytest.raises(ValueError):
        parse_value(bad, "Ω", "Ω")


def test_bilingual_header():
    assert map_headers(["Sample ID", "电阻 Resistance(Ω)", "通道", "电容值（µF）"]) == {
        "sample_id": Column(0),
        "resistance": Column(1, "Ω"),
        "capacitance": Column(3, "uF"),
    }
    assert map_headers(
        ["频率 Frequency (Hz)", "Gain 增益 / dB", "Time_s", "温度[℃]", "Voltage Drift (mV)"]
    ) == {
        "frequency": Column(0, "Hz"),
        "gain": Column(1, "dB"),
        "time": Column(2, "s"),
        "temperature": Column(3, "°C"),
        "drift": Column(4, "mV"),
    }


def test_conflicting_headers():
    with pytest.raises(ValueError, match="单位"):
        map_headers(["电阻 (mV)"])
    with pytest.raises(ValueError, match="重复"):
        map_headers(["R (kΩ)", "电阻 (Ω)"])


@pytest.mark.parametrize(("number", "dest"), [("1 MV", "mV"), ("10 mHz", "MHz"), ("5 MΩ", "mV")])
def test_unsafe_prefix_or_dimension_is_not_guessed(number, dest):
    with pytest.raises(ValueError):
        parse_value(number, dest, dest)
