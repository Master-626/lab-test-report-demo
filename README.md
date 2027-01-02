# CSV / Excel 测试报告自动化

[![CI](https://github.com/Master-626/lab-test-report-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/Master-626/lab-test-report-demo/actions/workflows/ci.yml)

本地演示从仪器导出文件、规格限到中英文实验报告的流程。四类电子测试全部使用固定种子生成的合成数据。可以直接向实验室、QA 团队或电子类研究生展示，无需接入外部服务。

[服务单页](sales/service_sheet_zh.pdf) · [中文报告](sales/sample_reports/zh/report_zh.pdf) · [英文报告](sales/sample_reports/en/report_en.pdf) · [可筛选的 Excel 报告](sales/sample_reports/zh/report_zh.xlsx)

## 定制服务：交付范围与适用场景

定制服务面向实验室、QA 团队和电子类研究生，适用于电阻、电容的来料或批次检验、增益扫频和温度循环漂移测试。需要在实验报告中列出可追溯的超限明细时，可按文件和行号回查原始读数。

- **数据清洗与单位统一** 识别中英文表头，去除空行与重复记录，标记缺失值和解析异常。
- **按规格限判定** 逐点核对上下限，汇总良率、均值、样本标准差、Cp 和 Cpk。
- **图表与超限明细** 按测试类型绘制趋势图、直方图、增益扫频曲线和温度循环曲线。每个超限点都标明原始文件和行号，Excel 数据另列工作表名。

| 方案 | 交付周期 | 数据范围 | 交付内容 |
| --- | --- | --- | --- |
| 试用单 · ¥399 | 24 小时内 | 1 份数据文件，最多 3 个参数 | 中文或英文报告 1 份，提供 Word 与 PDF，含结果表和图表 |
| 标准单 · ¥699 | 2-3 个工作日 | 最多 10 个文件，最多 20 个参数 | 中英文双语 Word、Excel、PDF 报告，另含清洗数据、独立 PNG 图表及 1 次修改 |

**请提供** 仪器导出的 CSV / XLSX 文件、规格限、目标值、单位和报告语言。扫频请注明频段。报告模板偏好或 Logo 可选。交付周期从数据、规格及报告要求确认后起算。

**演示范围** 当前演示覆盖电阻、电容、增益和电压漂移四类参数与双侧规格。其他参数、复杂多级表头、单独单位列、日期型时间戳、旧版 XLS、未缓存公式及客户自有报告模板需另行适配。

请通过本仓库的 [GitHub Issues](https://github.com/Master-626/lab-test-report-demo/issues) 联系。公开留言只需描述需求，请勿上传原始数据。提供文件前请移除个人身份及无关敏感信息。文件在本地处理，仅用于本次交付，不作公开展示。

![左侧为带混合单位、重复值和空行的电阻 CSV，右侧为合并五个文件后的中文报告摘要](sales/screenshots/before_after.png)

## 一键演示

需要 Python 3.11 或更新版本。进入项目根目录后先创建虚拟环境并安装依赖

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[gui,test]'
```

然后运行

```bash
./run_demo.sh
```

脚本会重新生成同名合成输入和规格文件，再输出双语报告。自有数据请放在单独目录，直接调用 CLI。只想处理已有样例时可使用

```bash
.venv/bin/python -m testreport run --input sample_inputs \
  --spec specs/spec_limits.yaml --out output --lang zh,en
```

`--input` 接受单个文件或目录，`--spec` 也接受 `specs/spec_limits.xlsx`。语言可选 `zh`、`en`、`zh,en`。安装后也可以用控制台入口，例如只生成英文版电容报告

```bash
.venv/bin/testreport run --input sample_inputs/02_capacitance.csv \
  --spec specs/spec_limits.xlsx --out output-cap --lang en
```

每次请指定专用输出目录。重跑会更新同名结果，并清理上次生成、此次不再适用的语言文件和图表。输入解析、规格校验与文档生成在替换结果前完成。请勿将数据源放在输出目录，也不要让两个进程共用同一个输出目录。

## 两分钟看懂样例

1. 查看 [处理前的 CSV](sales/screenshots/before_raw_csv.png) 或 [多表 Excel](sales/screenshots/before_raw_excel.png)。第一个 CSV 包含仪器说明、重复行、缺失读数和三种电阻单位。
2. 打开中文报告首页。5 个文件、6 张数据表合计保留 **608** 个测量点，其中 39 个扫频过渡带点只展示。其余 569 点中 562 点合格，7 点超限，良率 **98.77%**。样例故意触发总体 **FAIL**。CLI 正常交付时退出码为 0。
3. 在 Excel 的“超规格明细”筛选电阻。回查 `01_resistance.csv` 第 14 行，`0.01013200 MΩ` 等于 10 132 Ω，高于 10 100 Ω 上限 32 Ω。另一个超限读数来自 `05_batch.xlsx` 的 `Lot-B-R` 第 33 行。
4. 对照“清洗日志”和“解析异常”。样例共去除 18 个空行、6 个重复行，执行 404 次数值换算，排除 12 个缺失项及 6 个解析错误。单独运行上面的电容命令可看到 101 / 101 点合格的 PASS 报告。

## 本地界面

```bash
.venv/bin/python -m streamlit run app.py
```

在本机打开 [http://127.0.0.1:8501](http://127.0.0.1:8501)。直接体验合成样例，或上传一份或多份 CSV / XLSX 和一份 YAML / XLSX 规格。选择语言后点击“生成报告”，预览判定和图表，下载 ZIP。修改选择会清除上一次的下载入口。

界面只监听回环地址，已关闭使用统计。临时处理目录在生成后清理，上传内容和 ZIP 可在当前会话内存中保留。建议只用脱敏的可信文件，演示结束后停止本地进程。

## 交付内容与目录

| 路径 | 内容 |
| --- | --- |
| `sample_inputs/` | 4 个脏 CSV 和 1 个含合并标题、2 个工作表的 XLSX |
| `specs/spec_limits.{yaml,xlsx}` | 等价的两种规格模板，通带与阻带各一行 |
| `output/{zh,en}/report_{zh,en}.{docx,xlsx,pdf}` | 每种语言各一套。Word 含封面摘要、方法、统计、图表、超限明细和清洗附录。Excel 含 Summary、条件格式、嵌图及可筛选明细 |
| `output/cleaned/cleaned_data.{csv,xlsx}` | 统一单位的长表，保留文件名、工作表、原始行、样品编号、测试条件、限值和判定 |
| `output/cleaned/cleaning_log.csv`、`parse_issues.csv` | 按文件及工作表汇总清洗计数，逐条列出缺失项和解析失败的原始内容与位置。清洗工作簿也包含这两张表 |
| `output/charts/{zh,en}/` | 电阻与电容各有趋势图、直方图，另有增益扫频和温循图。样例每种语言 6 张 PNG |
| `output/summary.json`、`summary.csv`、`out_of_spec.csv` | JSON 含总体、分规格统计、超限点、日志与公式。两个 CSV 分别提供分规格统计和超限明细 |
| `output/manifest.json` | 本次文件清单及报告编号。编号由源文件名、内容和适用规格计算 |
| `sales/` | 服务单页 MD / PDF / PNG、`screenshots/` 前后对比与报告截图、`sample_reports/{zh,en}/` 可直接展示的 6 份样例报告 |
| `testreport/`、`tests/`、`scripts/` | 处理与渲染代码、自动化测试、样例生成与销售材料构建脚本 |

`output/` 和 `.venv/` 不纳入 Git。生成的样例输入、规格文件以及 `sales/` 下的交付样品均随仓库提供。

## 输入约定

每个 CSV 或 XLSX 工作表放一张数据表，前 60 行内有一行可识别的列名。支持前置仪器说明、合并大标题和空行。目录只读第一层，忽略隐藏文件、Excel 临时文件和本次指定的规格文件。CSV 优先 UTF-8（可带 BOM），其次 GB18030，分隔符支持逗号、分号和制表符。

| 规格参数 | 测量列表头举例 | 额外列 | 可用单位举例 |
| --- | --- | --- | --- |
| `resistance` | `电阻值 (kΩ)`、`Resistance [Ω]` | 建议提供样品编号 | Ω、kΩ、MΩ、mΩ |
| `capacitance` | `电容值 [nF]`、`Capacitance (uF)` | 建议提供样品编号 | pF、nF、uF / µF、F |
| `gain` | `Gain 增益 / dB` | 必须有频率，如 `Frequency (Hz)` | dB，频率可为 Hz、kHz、MHz |
| `drift` | `电压漂移 [mV]`、`Voltage Drift (V)` | 必须有时间与温度，如 `Elapsed (min)`、`温度 (℃)` | V、mV、uV，时间可为 s、min、h，温度为 ℃ 或 °C |

- 样品编号可用 `Sample ID`、`样品编号`、`序号` 等。同一行有多个支持的测量列时，每列生成独立的测量点。其他列不参与统计。
- 支持小数和科学计数。单位按单元格后缀、表头、规格单位依次取值。条件列无单位时按 Hz、min、°C 处理。大小写有意义，`MΩ` 与 `mΩ` 不可混用。
- 在同一数据表内，只有带有效编号、时间或频率标识且整行去除首尾空白后完全相同的记录才去重。相同读数可以是不同样品。原始行号从 1 开始，包括前置说明和空行。
- 缺失值、`N/A`、错误码和不匹配的单位记入异常明细，不补零、不插值。空行计数包含表头前的空行。换算次数按发生数值缩放的字段计，不统计等价符号替换。
- 供电子表格打开的 CSV 中，可能被识别为公式的文本前加单引号。数值列保留数值，XLSX 中输入文本按字符串写入。

## 规格与统计方法

YAML 使用 `limits` 列表。XLSX 使用首张表，第一行是同名字段。以下是一条电阻规格

```yaml
limits:
  - parameter: resistance
    unit: Ω
    lsl: 9900
    usl: 10100
    target: 10000
    name_zh: 电阻
    name_en: Resistance
```

`name_zh` 和 `name_en` 可以省略。双侧限值须满足 LSL < USL 且目标值在限内。增益可同时给出 `min_hz`、`max_hz` 定义闭区间，各频段不可重叠。样例通带为 100 Hz 至 10 kHz，阻带为 100 kHz 至 1 MHz。未落入任何指定频段的点标为 `UNRATED` 并保留在图中。

- 按规格合并来源，使用未做展示舍入的数值判定。LSL ≤ 实测值 ≤ USL 为 PASS，任一已判定点超限即总体 FAIL。点良率按合格点数除以已判定点数计算，分母不含缺失、无效或未判定点。
- 均值、最小值、最大值及样本标准差包含超限点。`sigma` 使用样本标准差 s，分母为 n − 1。Cp = (USL − LSL) / (6s)，Cpk = min(USL − 均值, 均值 − LSL) / (3s)。
- n < 2 或 s = 0 时不计算 Cp、Cpk 和正态拟合。不可用的统计量在 JSON 中为 null。扫频、温循随工况变化，合并批次也可能存在差异，能力指数和拟合曲线仅供描述，不能单独证明过程稳定或正态性。
- 没有对应规格、测量列全部无效、缺必要条件列或整次无可判定点时中止并报告原因。规格中没有对应输入的参数不进入报告。某个频段没有采样时，该频段显示 N/A。报告不核验计划样本量。

## 复现、测试与环境

```bash
.venv/bin/python scripts/make_samples.py           # 固定种子 731904，重建样例和规格
.venv/bin/python -m pytest -q                     # 包含真实 CLI、Office 重开和 AppTest
./run_demo.sh                                    # 在 output/ 下生成双语样例
.venv/bin/python -m scripts.build_sales           # 从该次样例更新 sales/
```

- 核心依赖与控制台入口在 `pyproject.toml`。项目使用 Python 3.11+。安装依赖：`python -m pip install -e '.[gui,test,sales]'`。
- 中文图表推荐系统 Noto Sans CJK SC，报告用 Carlito 与 Noto Sans CJK SC。可用 `fc-match "Noto Sans CJK SC"` 检查实际字体。LibreOffice 的 `soffice` 不可用时跳过 PDF 并提示，其他文件照常生成。
- 销售材料构建另需 LibreOffice、Google Chrome 或 Chromium 与 Poppler 的 `pdftoppm`、`pdftotext`。脚本校验合成样例摘要后复制报告，用本地无头 Chrome 渲染 HTML 和 Markdown 单页，用 PDF 实际页面导出截图。更换联系方式时保留单页 Markdown 的段落结构。
- Excel 嵌图和汇总是本次导出快照，改动数据或规格后请重新生成。

## 相关项目

[batch-diff](https://github.com/Master-626/batch-diff) 用于对比两批设备的测试 CSV，可直接查看[在线演示](https://master-626.github.io/batch-diff/demo/)。
