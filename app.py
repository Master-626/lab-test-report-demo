"""Streamlit front end. Start with .venv/bin/python -m streamlit run app.py."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import streamlit as st

from testreport.pipeline import INPUT_ERRORS, run

ROOT = Path(__file__).resolve().parent


def _store(folder, upload):
    name = Path(upload.name.replace("\\", "/")).name
    path = folder / name
    if not name or path.exists():
        raise ValueError(f"文件名缺失或重复，请检查 {name}")
    path.write_bytes(upload.getvalue())
    return path


def make_bundle(uploads, spec, langs):
    with TemporaryDirectory(prefix="testreport-ui-") as tmp:
        base = Path(tmp)
        if uploads is None:
            source = ROOT / "sample_inputs"
            limits = ROOT / "specs/spec_limits.yaml"
        else:
            source = base / "inputs"
            source.mkdir()
            for upload in uploads:
                _store(source, upload)
            limits = _store(base, spec)
        output = base / "reports"
        report = run(source, limits, output, langs)
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(output))
        has_pdf = all((output / lang / f"report_{lang}.pdf").is_file() for lang in langs)
        plots = output / "charts" / langs[0]
        preview = plots / "resistance_trend.png"
        if not preview.exists():
            preview = min(plots.glob("*.png"))
        return report.run_id, report.overall, buffer.getvalue(), has_pdf, preview.read_bytes()


def clear_previous():
    st.session_state.pop("bundle", None)


def main():
    st.set_page_config(page_title="电子测试报告", layout="centered")
    st.caption("QA    /    本地演示")
    st.title("CSV / Excel 测试报告")
    st.write("清洗仪器导出数据，按规格逐点判定，生成可追溯的 Word、Excel 和 PDF 报告。")
    mode = st.radio(
        "数据来源", ["使用合成样例", "上传 CSV / Excel"], horizontal=True, on_change=clear_previous
    )
    files = spec = None
    if mode == "使用合成样例":
        st.info(
            "4 份 CSV 和 1 份多表 Excel，覆盖电阻、电容、增益扫频与温度循环。样例包含预设超限点。"
        )
    else:
        files = st.file_uploader(
            "仪器导出文件",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            on_change=clear_previous,
        )
        spec = st.file_uploader(
            "规格限文件", type=["yaml", "yml", "xlsx"], on_change=clear_previous
        )
        st.download_button(
            "下载规格模板",
            (ROOT / "specs/spec_limits.xlsx").read_bytes(),
            file_name="spec_limits.xlsx",
        )
    options = {"中英文双语": ("zh", "en"), "中文": ("zh",), "English": ("en",)}
    language = st.radio("报告语言", list(options), horizontal=True, on_change=clear_previous)
    st.caption("仅在本机生成。请使用脱敏文件，转换后临时目录自动清理。")
    if st.button(
        "生成报告", type="primary", disabled=files is not None and (not files or spec is None)
    ):
        clear_previous()
        try:
            with st.spinner("正在清洗、制图并转换报告…"):
                st.session_state.bundle = make_bundle(files, spec, options[language])
        except INPUT_ERRORS as exc:
            st.error(f"生成失败，请检查输入文件。{exc}")
    if "bundle" in st.session_state:
        run_id, overall, archive, has_pdf, preview = st.session_state.bundle
        st.divider()
        st.subheader(f"报告已生成  ·  TR {run_id}")
        for col, label, value in zip(
            st.columns(4),
            ["总体判定", "测量点良率", "判定点数", "超规格点"],
            [overall["status"], f"{overall['yield_pct']:.2f}%", overall["n"], overall["failed"]],
        ):
            col.metric(label, value)
        if not has_pdf:
            st.warning("LibreOffice 不可用或转换失败，ZIP 中未包含全部 PDF。")
        st.download_button(
            "下载报告 ZIP",
            archive,
            file_name=f"testreport_{run_id}.zip",
            mime="application/zip",
            type="primary",
        )
        st.image(preview, caption="图表预览")


if __name__ == "__main__":
    main()
