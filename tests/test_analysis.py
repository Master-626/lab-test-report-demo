import pytest
import yaml
from conftest import INPUT, SPEC

from scripts.make_samples import generate
from testreport.analysis import analyze, statistics
from testreport.specs import load_limits


def test_reproducible_files_and_equivalent_limits(tmp_path):
    generate(tmp_path)
    for folder in [INPUT, SPEC.parent]:
        for path in folder.iterdir():
            assert path.read_bytes() == (tmp_path / folder.name / path.name).read_bytes()
    assert load_limits(SPEC) == load_limits(SPEC.with_suffix(".xlsx"))
    assert analyze(INPUT, SPEC).json_data() == analyze(INPUT, SPEC.with_suffix(".xlsx")).json_data()


@pytest.mark.parametrize("change", ["overlap", "target", "range", "units"])
def test_bad_spec_is_rejected(tmp_path, change):
    limits = yaml.safe_load(SPEC.read_text())["limits"]
    if change == "overlap":
        limits[3]["min_hz"] = limits[2]["max_hz"]
    elif change == "target":
        limits[0]["target"] = 11000
    elif change == "range":
        limits[0]["lsl"] = limits[0]["usl"]
    else:
        limits[0]["unit"] = "V"
    path = tmp_path / "test.yaml"
    path.write_text(yaml.safe_dump({"limits": limits}))
    with pytest.raises(ValueError, match="规格"):
        load_limits(path)


def test_real_counts_and_traceability(result):
    assert result.overall == {
        "n": 569,
        "passed": 562,
        "failed": 7,
        "yield_pct": pytest.approx(98.76977153),
        "status": "FAIL",
        "files": 5,
        "unrated": 39,
        "retained": 608,
    }
    assert [(p.source_file, p.sheet, p.source_row) for p in result.failures] == [
        ("01_resistance.csv", "", 14),
        ("01_resistance.csv", "", 87),
        ("03_gain.csv", "", 61),
        ("03_gain.csv", "", 130),
        ("04_cycle.csv", "", 45),
        ("04_cycle.csv", "", 115),
        ("05_batch.xlsx", "Lot-B-R", 33),
    ]
    assert len(result.logs) == 6
    assert result.total("duplicates") == 6
    assert result.total("blank_rows") == 18
    assert result.total("conversions") == 404
    assert result.total("missing") == 12
    assert result.total("invalid") == 6
    assert len(result.issues) == 18
    assert result.logs[-1].header_row == 4
    assert result.logs[0].header_row == 5
    assert result.summary[1]["status"] == "PASS"
    assert result.summary[2]["n"] == 78 and result.summary[3]["n"] == 41


def test_capability_by_hand():
    # mean = 2, sum of squared deviations = 2, s = sqrt(2/(3-1)) = 1.
    s = statistics([1, 2, 3], 0, 6)
    assert s == {"mean": 2, "sigma": 1, "min": 1, "max": 3, "cp": 1, "cpk": pytest.approx(2 / 3)}
    assert statistics([1, 2, 3], 3, 9)["cpk"] == pytest.approx(-1 / 3)


@pytest.mark.parametrize(("data", "s"), [([], None), ([0.1], None), ([0.1, 0.1, 0.1], 0)])
def test_insufficient_variation(data, s):
    row = statistics(data, 0, 1)
    assert row["cp"] is None and row["cpk"] is None and row["sigma"] == s


def test_mixed_unit_boundaries_and_duplicate_handling(tmp_path):
    path = tmp_path / "dirty.csv"
    path.write_text(
        "EXPORT\n\n样品编号;电阻(kΩ);Capacitance[nF]\n"
        "A1;9.9;0.1uF\nA1;9.9;0.1uF\nA2;0.0101MΩ;N/A\n"
        "A3;10.10001;1mV\nA4;9.9;100\n",
        encoding="gb18030",
    )
    data = analyze(path, SPEC)
    assert [p.value for p in data.points] == [9900, 100, 10100, 10100.01, 9900, 100]
    assert [p.source_row for p in data.failures] == [7]
    assert [p.source_row for p in data.issues] == [6, 7]
    log = data.logs[0]
    assert (log.blank_rows, log.duplicates, log.missing, log.invalid) == (1, 1, 1, 1)


def test_identical_readings_without_ids_are_retained(tmp_path):
    path = tmp_path / "same.csv"
    path.write_text("Resistance (Ω)\n10000\n10000\n")
    data = analyze(path, SPEC)
    assert data.overall["n"] == 2 and data.overall["status"] == "PASS"


def test_frequency_scope_and_bad_axis(tmp_path):
    path = tmp_path / "sweep.csv"
    path.write_text("频率(kHz),增益(dB)\n0.1,19\n10,21\n20,1000\n100,-15\n1000,-65\n0,2\n")
    data = analyze(path, SPEC)
    assert [p.status for p in data.points] == ["PASS", "PASS", "UNRATED", "PASS", "PASS"]
    assert data.overall["yield_pct"] == 100
    assert data.issues[0].field == "frequency"
    assert data.issues[0].source_row == 7


@pytest.mark.parametrize(
    "body",
    [
        "标题\n未知字段\n1\n",
        "Gain (dB)\n10\n",
        "电阻\nN/A\n",
        "Frequency (Hz),Gain(dB)\n50000,20\n",
    ],
)
def test_no_silent_pass(tmp_path, body):
    path = tmp_path / "bad.csv"
    path.write_text(body)
    with pytest.raises(ValueError):
        analyze(path, SPEC)


def test_empty_column_in_wide_export_fails(tmp_path):
    path = tmp_path / "mixed.csv"
    path.write_text("id,电阻值 (kΩ),电容 [nF]\nX,10,N/A\nY,10,ERR\n")
    with pytest.raises(ValueError, match="capacitance"):
        analyze(path, SPEC)


def test_unidentified_repeated_value_is_not_a_duplicate(tmp_path):
    path = tmp_path / "unidentified.csv"
    path.write_text("ID,电阻值 (kΩ)\n,10\n,10\n")
    assert analyze(path, SPEC).overall["n"] == 2


def test_missing_spec_and_optional_names(tmp_path):
    spec = tmp_path / "custom.yml"
    spec.write_text("limits:\n- {parameter: 电容, unit: uF, LSL: 0.095, USL: 0.105, target: 0.1}\n")
    with pytest.raises(ValueError, match="缺少 resistance 规格"):
        analyze(INPUT / "01_resistance.csv", spec)
    data = analyze(INPUT / "02_capacitance.csv", spec)
    assert data.limits[0].name_en == "Capacitance"
    assert data.limits[0].name_zh == "电容"
    assert data.summary[0]["mean"] == pytest.approx(0.100012, abs=1e-6)


def test_parameter_name_in_banner_does_not_hide_header(tmp_path):
    path = tmp_path / "banner.csv"
    path.write_text("Resistance\nDEMO-B\n\nSample ID,电阻值(kΩ)\nA,10\nB,10.2\n")
    data = analyze(path, SPEC)
    assert data.logs[0].header_row == 4
    assert data.logs[0].blank_rows == 1 and data.logs[0].metadata_rows == 2
    assert data.failures[0].source_row == 6
