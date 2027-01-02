# 工科 QA 自检报告（Round 07 — 2026-12-31）

## 1. 测试执行摘要
- **命令**：`PYTHONPATH=. pytest -v`
- **结果**：**57 / 57 passed**（耗时 1.86s，零新增第三方依赖）
- **新增测试文件**：`tests/test_html_evidence_report.py`（6 项端到端安全与可复现对抗测试）

## 2. R07 核心对抗验证矩阵
1. **BEM800 全要素模拟毕设一键体检导出**：覆盖 OMML 公式段落（`m:oMath`）、`<w:tbl>` 工程参数表（`1,541.66 kW` / `136.08 m²`）、GB/T 7714-2025 引文与参考文献（*Li et al., Energies 2025, 18(18): 4955*）及完整 BEM800 中英文摘要，全部零错误通过并生成 64 位 SHA-256 报告摘要。
2. **零外链 & 零 JS 离线安全不变量**：断言生成的 HTML 中绝对不含 `http://`、`https://`、`fetch(`、`XMLHttpRequest`、`importScripts` 与 `<script`，确保答辩现场/涉密离线环境安全打开。
3. **严格 XSS 注入防御**：向论文正文注入 `<script>alert("xss")</script>` 与 `" onerror="evil()`，断言在 Diff 与明细视图中 100% 转义为安全实体，彻底杜绝类似 `dataprov` 历史 HTML 注入漏洞。
4. **改写前后 Diff + SHA-256 哈希链存证 + Layer-2 Canary 融合**：验证 `--before-docx` 字符级 `<del>`/`<ins>` 对比、`--audit-log` 哈希链完整性核验与 `--canary-json` 官方转黑率展示；未传入 Canary 时强制诚实标为 `NOT_MEASURED`。
5. **CLI 失败门禁与可复现构建**：表格注入冲突（`136.08 → 139.99`）时 `export-report` 仍输出可读 HTML 诊断报告并返回非零退出码 `1`；设定 `SOURCE_DATE_EPOCH` 时两次构建输出完全相同的 HTML SHA-256。
6. **全量历史回归（R02–R06）**：全部 51 项既有测试 100% 通过。
