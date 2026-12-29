"""Command-line entry point."""

import argparse
from pathlib import Path

from .pipeline import INPUT_ERRORS, run


def main(argv=None):
    parser = argparse.ArgumentParser(prog="testreport", description="本地 CSV / Excel 测试报告")
    subcommands = parser.add_subparsers(dest="action", required=True)
    report = subcommands.add_parser("run", help="清洗、判定并生成报告")
    report.add_argument("--input", type=Path, required=True, help="CSV、XLSX 文件或所在目录")
    report.add_argument("--spec", type=Path, required=True, help="规格文件 (.yaml / .yml / .xlsx)")
    report.add_argument("--out", type=Path, required=True, help="专用输出目录")
    report.add_argument("--lang", default="zh,en", help="逗号分隔的 zh、en，默认两者")
    args = parser.parse_args(argv)
    try:
        data = run(args.input, args.spec, args.out, tuple(s.strip() for s in args.lang.split(",")))
    except INPUT_ERRORS as exc:
        parser.error(str(exc))
    o = data.overall
    print(
        f"TR {data.run_id}   {o['status']}   良率 {o['yield_pct']:.2f}%  "
        f"({o['passed']}/{o['n']})   超限 {o['failed']}   未判定 {o['unrated']}"
    )
    print(f"报告已生成  {args.out.resolve()}")


if __name__ == "__main__":
    main()
