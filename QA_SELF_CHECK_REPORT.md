# eng_deai_guard (R05) 工科 QA 自检报告

- **执行环境**：Linux Sandbox / Python 3.11.2 / `pytest 9.2.0` / `python-docx 1.1.2` / `beautifulsoup4 4.15.0`
- **回归结果**：**41 passed, 0 failed**（耗时 `1.28s`）
- **依赖与许可审计**：零新增第三方 pip 依赖；100% 净室原生实现，严格遵循 BSD-2-Clause / MIT / Apache-2.0 许可边界，零拷贝 GPL/AGPL/NC 代码。

## 分模块对抗验证清单
1. **`tests/test_table_prose_audit.py`（3 项全通过，R05 新增）**：
   - 验证含横向合并（`w:gridSpan=2`）与纵向合并（`w:vMerge restart→continue`）的 3×3 表格准确去重为 7 个逻辑单元格（彻底避免 `python-docx` 9 格重复读取）；
   - 验证煤油冷却器参数表（`1,541.66 kW`、`136.08 m²`、`33.46 kPa`、`24 块`）与正文一致时 `passed == True`；
   - 验证对抗篡改（`136.08 → 136.8 m²`、`33.46 kPa → MPa`、`24 → 20 块`）全部精准触发 `TABLE_PROSE_VALUE_MISMATCH` 与 `TABLE_PROSE_UNIT_MISMATCH`。
2. **`tests/test_citation_audit.py`（3 项全通过，R05 新增）**：
   - 验证 `[1-3, 5, 7–8]` 区间展开与倒序 `[5-2]` 报错；
   - 验证干净的 GB/T 7714-2025（含 `[S]`、`[J]`、`[PP]` 与跨行续行）毕设样本 100% 通过；
   - 验证对抗用例精准拦截悬空引文 `[9]`、孤立文献 `[6]`、禁引教材 `[M]` 红线（`TEXTBOOK_BAN_VIOLATION`）及与 34 篇基线数量不符。
3. **既有回归模块全部通过**：`test_validator.py`（11 项）、`test_ooxml_guard.py`（4 项）、`test_safe_report_parser.py`（6 项）、`test_rhythm_profiler.py`（5 项）、`test_canary_and_align.py`（3 项）、`test_provenance.py`（2 项）、`test_cli.py`（4 项，覆盖全部 11 个子命令）。

## 诚实边界声明
本工具包所有本地检查均属 **Layer 1 全稿工科防翻车与结构护栏层**，不等同于知网/维普官方商业 AIGC 分数；全稿改写前仍须通过 `canary-sample` + `compare-canary` 完成官方 2,000–3,000 字小样本 A/B 真值校准。
