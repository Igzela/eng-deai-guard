# 工科毕设 AIGC 降重实验室 — 研发看板（R05 同步版）

更新时间：2026-12-31（锚定《年产198000吨煤油冷却器的设计》`BEM800-0.4/0.3-136-4.5/25-4I`）

## 已完成（Done）
- **R01（2026-12-29）**：完成 `FuChuanPro/AIGCkiller` 源码审计、8 个候选仓扫雷与 2026 知网/维普新规核查。
- **R02（2026-12-30）**：交付 `eng_deai_guard_R02.zip`（三层零损耗校验 + OMML 安全写回，16/16 `pytest`）。
- **R03（2026-12-31）**：交付 `eng_deai_guard_R03.zip`（反 Zip-Slip 报告解析 + 零 GPU 跨段节奏指纹 + 写后 SHA-256 XML 不变性门禁 + `SKILL_ENG_THESIS_DEAI.md`，29/29 `pytest`）。
- **R04（2026-12-31）**：交付 `eng_deai_guard_R04.zip`（8-char IDF 模糊对齐 + 分章 2,000–3,000 字 A/B 探针抽样/配对/降幅对比 + 纯标准库 SHA-256 哈希链存证，34/34 `pytest`）。
- **R05（2026-12-31）**：完成 `python-mammoth` / `scientific-writing-skills` / `gbt7714_check` / `citeguard-cn` 等 5 仓净室拆解；交付 `eng_deai_guard_R05.zip`（新增 `table_prose_audit.py` 原生 `<w:tbl>` 合并单元格解析与表文数值/单位一致性核查、`citation_audit.py` GB/T 7714-2025 引文一对一核验与禁引教材 `[M]` 红线守卫、`audit-tables` / `audit-citations` CLI，**41/41 `pytest` 通过**，零新增第三方依赖）。

## 下一轮优先候选（Backlog — R06 候选）
1. **中英双语术语锁定与外文翻译一致性校验器**（锚定 *Li et al., Energies 2025, 18(18): 4955* 外文翻译初稿及中英文摘要，确保专有名词、型号、单位与数值在中英文版本间零漂移）。
2. **单页静态 HTML 审阅报告与答辩证据包导出器**（纯标准库生成，将 `inspect-docx`、`rhythm-check`、`audit-tables`、`audit-citations`、`compare-canary` 与 `verify-audit` 汇总为一页可打印审阅看板）。
3. **可选 `pdfplumber`（MIT）PDF 官方报告标红直读后端**（供仅下载到纯 PDF 报告时无缝接入 `parse-report` 与 `align-report`）。
4. **跨段合窗（300–550 字）抗漂移边界检测与分段改写助手**（防止局部单段改写后相邻两段拼接处触发知网跨段窗告警）。

## 外部开源仓库已审计去重清单（共 33 个，后续轮次自动跳过）
1–28（R01–R04）：`FuChuanPro/AIGCkiller`, `JunyangD/ai-write-skill`, `ssamba1/untell`, `free-revalution/AIGC-Detector-Pro`, `wanlizzm/aigc-deslop`, `ahans30/Binoculars`, `Gx664/AIGC`, `clolckliang/aigc-detector-toolkit`, `chi111i/BypassAIGC`, `nielstron/quantulum3`, `op7418/Humanizer-zh`, `FZJ-IEK3-VSA/quinex-utils`, `gh-aswanth/docx_walking`, `sunt05/docx-comments`, `balalofernandez/docx-revisions`, `JSv4/Python-Redlines`, `ivanbicalho/python-docx-replace`, `tenuo-ai/safe_unzip`, `jsvine/pdfplumber`, `ossf/python-secure-coding-guide`, `tbhb/vale-ai-tells`, `k1y0miiii/ru-ai-text-detector`, `tanyaqiongcode/paperlens`, `rajfirke/provena`, `Mikasa91126/CQUT-AI-Detect`, `mokawa3018-ctrl/chinese-aigc-text-detector`, `wang-h/bilingual_term_extractor`, `seun-john/reviewtrace`, `jomardyan/DOCX-DIFF`。
29–33（R05 新增）：
29. `mwilliamson/python-mammoth`（BSD-2-Clause）
30. `dvdsosa/scientific-writing-skills`（MIT）
31. `KalarisLabs/research-agent-skills`（MIT）
32. `zxyasfas/gbt7714_check`（MIT）
33. `kkk431/citeguard-cn`（Apache-2.0） / `markrussinovich/refchecker`（MIT）
（避雷登记：GPL-3.0 `ingmarboeschen/tableParser`、`hplisiecki/statcheck_python`、`MicheleNuijten/statcheck`；AGPL-3.0 `ChHsiching/chhsich-thesis-aigc-skills`、`jasoncheng7115/jt-doc-tools`；非商用/非 OSI `bahayonghang/academic-writing-skills`、`stephenlzc/humanize-mba-text-skill` v2+；付费引流 `ycc77cn/aigc-humanizer`；许可冲突 `redleafnew/Chinese-STD-GB-T-7714-related-csl`。）
