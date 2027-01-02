# Casual 科研实验室 · 研发看板（R13 更新于 2027-01-02）

## 下一轮候选（Backlog）
- **R14 优先候选**：争议申诉辅助包生成器（借鉴 `mantonlove/AIGC-risk-audit` MIT：把 Git 提交记录、热力/强度计算书、FreeCAD 模型/工程图文件指纹与 SHA-256 哈希链自动打包为结构化答辩申诉说明与离线 HTML 附件）。
- `auto-rewrite` 新增 `--platform zh_translation` 去机翻味润色模式，与 `audit-translation` 形成外文翻译“检→改→验”闭环。
- 新增 `clean-invisible` 一键无损清理 `.docx` 正文零宽字符/软连字符命令（100% 保护 `<m:oMath>` 与 `<w:fldChar>` 域代码不变性）。

## 已完成（R01–R13）
- **[2026-12-29] R01**：AIGCkiller 逐行安全审计 + 8 仓横向对比 + 知网/维普 2026 升级调研。
- **[2026-12-30] R02**：`eng_deai_guard_R02.zip`（工科零损耗校验器 + OMML 安全写回，16/16 pytest）。
- **[2026-12-31] R03**：`eng_deai_guard_R03.zip`（反 Zip Slip 安全报告解析 + 零 GPU 节奏指纹 + SHA-256 XML 不变性门禁，29/29 pytest）。
- **[2026-12-31] R04**：`eng_deai_guard_R04.zip`（报告-段落模糊对齐 + 分章 2,000–3,000 字 A/B Canary + SHA-256 存证链，34/34 pytest）。
- **[2026-12-31] R05**：`eng_deai_guard_R05.zip`（原生 `<w:tbl>` 表文数值一致性 + GB/T 7714-2025 引文与禁引教材 `[M]` 守卫，41/41 pytest）。
- **[2026-12-31] R06**：`eng_deai_guard_R06.zip`（中英双语数值/国标号对齐 + 单向换热器术语锁 + 英文摘要结构化去 AI 诊断，51/51 pytest）。
- **[2026-12-31] R07**：`eng_deai_guard_R07.zip`（单页离线 A4 可打印静态 HTML 审阅与答辩证据包，57/57 pytest）。
- **[2027-01-01] R08**：`eng_deai_guard_R08.zip`（`auto-rewrite` 一键自动降 AI 改写闭环 + `audit-crossrefs` 图表公式交叉引用与近重复句审计，16 个 CLI 子命令，67/67 pytest）。
- **[2027-01-01] R09**：`eng_deai_guard_R09.zip`（非破坏性 Word `<w:comment>` 批注注入引擎 + `~$` 锁文件防覆盖门禁 + `auto-rewrite --comment-protected` & `--variants N` 多候选择优，17 个 CLI 子命令，71/71 pytest）。
- **[2027-01-01] R10**：`eng_deai_guard_R10.zip`（`audit-crossrefs` 全量接入 `export-report` 单页离线 HTML 答辩证据包 + `--annotate-out` 一键导出全维 Word 原生审阅批注副本，17 个 CLI 子命令，73/73 pytest）。
- **[2027-01-02] R11**：`eng_deai_guard_R11.zip`（外文翻译专稿逐段中英对齐 + 换热器术语锁 + 全文跨段术语一致性 + 中文“翻译腔/机翻味”检测 + `--annotate-out` 原生 Word 批注导出，18 个 CLI 子命令，79/79 pytest）。
- **[2027-01-02] R12**：`eng_deai_guard_R12.zip`（CVE 门禁 PDF 标红/标橙直读后端：`pdfminer.six >= 20251230` 拦截 CVE-2025-64512/CVE-2025-70559，双通道解析前景红橙字与背景高亮矩形，18 个 CLI 子命令，84/84 pytest）。
- **[2027-01-02] R13**：`eng_deai_guard_R13.zip`（**跨段合窗抗漂移边界检测 + 隐藏不可见字符体检**：`rhythm_profiler.py` 新增 UTF-8 `zlib` 压缩率、相邻滑窗对称 NCD 边界漂移与零宽字符/BOM/软连字符扫描，全量接入 `rhythm-check` 与 `export-report --annotate-out`，18 个 CLI 子命令，**88/88 pytest 全通过**，核心零新增依赖）。

## 外部开源仓库去重清单（累计 86 个许可仓 + 18 个避雷仓）
- **R13 新增 2 个许可仓**：`hara-seihun/alpha-normalised-ncd`（MIT）、`swaylq/humanize-chinese`（MIT）。
