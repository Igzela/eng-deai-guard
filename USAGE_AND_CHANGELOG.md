# eng_deai_guard (R05) 使用指南与变更日志

面向《年产198000吨煤油冷却器的设计》（`BEM800-0.4/0.3-136-4.5/25-4I`）的净室工科毕设 AIGC 降重、全稿表文一致性、GB/T 7714 引文守卫、官方 A/B 探针与防篡改存证工具包。

## 三步快速上手

```bash
# 1. 解压并安装依赖（Python 3.10+，零 GPU，零新增第三方依赖）
unzip eng_deai_guard_R05.zip -d eng_deai_guard_R05 && cd eng_deai_guard_R05
pip install -r requirements.txt

# 2. 运行全量对抗测试（41/41 通过）
PYTHONPATH=. pytest -v

# 3. 执行全稿表文参数一致性核查 + GB/T 7714-2025 引文与 34 篇禁引教材红线体检
PYTHONPATH=. python3 -m eng_deai_guard.cli audit-tables --docx 毕业设计说明书初稿.docx
PYTHONPATH=. python3 -m eng_deai_guard.cli audit-citations --docx 毕业设计说明书初稿.docx --std 2025 --expected-count 34
```

## CLI 全部 11 个子命令速查
- `audit-tables`（R05 新增）：原生 OOXML `<w:tbl>` 逻辑网格解析（支持 `w:gridSpan`/`w:vMerge`/`w:gridBefore` 不重复读取），自动核对参数汇总表与正文叙述之间的数值与物理单位矛盾。
- `audit-citations`（R05 新增）：核验正文 `[1]`/`[1-3]`/`[4,5]` 上标引文与「参考文献」一对一对应（悬空引文 `ERROR`、孤立文献 `WARNING`）、连续编号、GB/T 7714-2015/2025 类型标识与禁引教材 `[M]` 红线（支持 `--expected-count 34`）。
- `inspect-docx`：逐段识别 `SAFE_PROSE` 与 `PROTECTED`（`<m:oMath>`、`<w:fldChar>`、物理上下标、图片等）。
- `rhythm-check`：零 GPU 300–550 字跨段滑窗节奏体检（句长 `CV`、`MATTR`、连续三段同开头碰撞）。
- `parse-report`：安全解析知网/维普 `.zip`/`.html` 报告（反 Zip Slip / 软链接 / 压缩炸弹）。
- `align-report`：基于 8-char 切片与 IDF 加权包含度将官方标红/标橙句对齐回 `.docx` 段落号。
- `canary-sample`：确定性分章抽取 2,000–3,000 字纯正文 A/B 探针（支持 `--pair-from-manifest` 配对复抽）。
- `compare-canary`：量化对比官方前后探针报告的标红转黑率与字数降幅（Layer 2 真值）。
- `validate`：校验单段改写或多变体矩阵（`cnki` / `cqvip` / `en_abstract`）。
- `safe-apply`：仅对 `SAFE_PROSE` 段落原子写回 + 写后 SHA-256 XML 不变性断言 + `--audit-log` 哈希链存证。
- `verify-audit`：校验 JSONL 写作过程存证哈希链完整性。

## Changelog
### R05 (2026-12-31)
- **新增 `table_prose_audit.py`**：吸收 `mwilliamson/python-mammoth`（BSD-2-Clause）直接遍历原生 `<w:tbl>/<w:tr>/<w:tc>` 的思路，彻底规避 `python-docx` 合并单元格重复读取缺陷，结合 `dvdsosa/scientific-writing-skills`（MIT）确定性校验范式，实现全稿参数表与正文数值/单位交叉一致性核查（`audit-tables`）。
- **新增 `citation_audit.py`**：吸收 `zxyasfas/gbt7714_check`（MIT）与 `kkk431/citeguard-cn`（Apache-2.0）架构，实现正文 `[1-3]`/`[4,5]` 上标展开、「参考文献」续行合并、一对一悬空/孤立核验、GB/T 7714-2015/2025（含 `[PP]`）类型标识检查与本科毕设禁引教材 `[M]` 红线硬阻断（`audit-citations`）。
- 全量回归测试由 34 项扩充至 **41/41 通过**，零新增第三方 pip 依赖。

### R04 (2026-12-31)
- 新增 `canary_and_align.py` 与 `provenance.py`（SHA-256 哈希链存证），34/34 `pytest` 通过。

### R03 (2026-12-31)
- 新增 `safe_report_parser.py`、`rhythm_profiler.py`、写后 SHA-256 不变性断言与 `SKILL_ENG_THESIS_DEAI.md`，29/29 `pytest` 通过。

### R02 (2026-12-30)
- 首个可运行净室工具包 `eng_deai_guard_R02.zip`（`validator.py` + `ooxml_guard.py` + `cli.py`），16/16 `pytest` 通过。
