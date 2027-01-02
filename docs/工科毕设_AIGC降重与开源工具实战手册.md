# **工科毕设 AIGC 降重与开源工具实战手册**

# **0\. 项目目标与冲刺进度看板**

* **核心目标**：在不重复造轮子的前提下，审计并整合全网优质开源降 AI 与校验工具，形成一套针对机械工程 / 过程装备本科毕业设计、可直接上手执行的降 AI 工作流与专属技能配置。  
* **核心原则**：系统 A（真实工程计算、CAD/CAE、国标与参考文献证据链）与系统 B（AIGC 风格去模板与降重适配）严格解耦，绝不以篡改工程事实、数据、公式或限定词为代价降低 AI 率。

## **Casual 科研实验室 · 研发看板（自主维护）**

**Casual 科研实验室 · 研发看板（更新于 2027-01-02，R13 已完成验收并交付 eng\_deai\_guard\_R13.zip，88/88 pytest 全通过）：**

* **下一轮候选（Backlog）**：  
  * R14 优先候选：争议申诉辅助包生成器（借鉴 [mantonlove/AIGC-risk-audit](https://github.com/mantonlove/AIGC-risk-audit) MIT：把 Git 提交记录、热力/强度计算书、FreeCAD 模型/工程图文件指纹与 SHA-256 哈希链自动打包为结构化答辩申诉说明与离线 HTML 附件）  
  * auto-rewrite 新增 \--platform zh\_translation 去机翻味润色模式，与 audit-translation 形成外文翻译“检→改→验”闭环  
  * 新增 clean-invisible 一键无损清理 .docx 正文零宽字符/软连字符命令（100% 保护 \<m:oMath\> 与 \<w:fldChar\> 域代码不变性）  
* **进行中（In Progress）**：  
  * 暂无（R13 已顺利交付验收，待开启 R14 冲刺）  
* **已完成**：  
  * \[2027-01-02\] R13：完成 [hara-seihun/alpha-normalised-ncd](https://github.com/hara-seihun/alpha-normalised-ncd)（MIT）与 [swaylq/humanize-chinese](https://github.com/swaylq/humanize-chinese)（MIT）2 仓净室拆解；交付 [eng\_deai\_guard\_R13.zip](https://drive.google.com/file/d/1dk010WdShVmNmpnYfzFzllWUboASJlsJ/view?usp=drivesdk)（新增 compute\_zlib\_ratio\_utf8 跨段合窗压缩率、symmetric\_ncd 相邻滑窗对称 NCD 突变及 audit\_invisible\_chars 零宽字符/软连字符体检，无缝接入 rhythm-check、export-report 与 Word 审阅批注；共 18 个 CLI 子命令，88/88 pytest 全通过，零新增依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2026-12-27\] FuChuanPro/AIGCkiller 公开仓库架构与知网/维普双分支核心规则预研  
  * \[2026-12-27\] 煤油冷却器毕设（BEM800-0.4/0.3-136-4.5/25-4I）核心参数、国标号与 34 篇文献红线同步  
  * \[2026-12-29\] Round 1：AIGCkiller 全套脚本逐行源码安全审计 \+ 8 个候选开源降 AI/检测仓库横向对比 \+ 2026 知网/维普升级动态与 RX 6800 本地烟雾测试选型（经 @llm-council 议会裁决）  
  * \[2026-12-30\] Round 2：净室拆解 quantulum3 / Humanizer-zh / quinex-utils \+ 交付可运行 Python 工具包 eng\_deai\_guard\_R02.zip（工科零损耗校验器 \+ OMML/域代码安全写回引擎 \+ CLI \+ 16/16 pytest 对抗回归全通过）  
  * \[2026-12-31\] R03：完成安全解压/报告标红解析与零 GPU 节奏指纹净室拆解；交付 eng\_deai\_guard\_R03.zip（新增 safe\_report\_parser.py、rhythm\_profiler.py、ooxml\_guard 写后 SHA-256 XML 不变性门禁、SKILL\_ENG\_THESIS\_DEAI.md 与 parse-report / rhythm-check CLI，29/29 pytest 全通过）  
  * \[2026-12-31\] R04：完成 paperlens / provena / CQUT-AI-Detect / chinese-aigc-text-detector 等 6 仓净室拆解；交付 eng\_deai\_guard\_R04.zip（新增 canary\_and\_align.py 报告-段落模糊对齐 \+ 分章 2,000–3,000 字 A/B Canary 探针抽样/配对/官方降幅对比、provenance.py 纯标准库 SHA-256 哈希链存证与拦截先落盘、4 个新 CLI 子命令，34/34 pytest 全通过，零新增第三方依赖）。  
  * \[2026-12-31\] R05：完成 python-mammoth / scientific-writing-skills / gbt7714\_check / citeguard-cn 等 5 仓净室拆解；交付 eng\_deai\_guard\_R05.zip（新增 table\_prose\_audit.py 原生 \<w:tbl\> 合并单元格解析与表文数值/单位一致性核查、citation\_audit.py GB/T 7714-2025 引文一对一核验与禁引教材 \[M\] 红线守卫、audit-tables / audit-citations CLI，41/41 pytest 全通过，零新增第三方依赖）。  
  * \[2026-12-31\] R06：完成 GongfaChen/back-translate-refinement / jman4162/slopscore / berenslab/llm-excess-vocab / tae898/de-llm / jaseg/wsdiff / lynote-ai/ai-text-detector 等 14 个许可仓净室拆解；交付 eng\_deai\_guard\_R06.zip（新增 bilingual\_audit.py 中英双语数值/国标号对齐、单向 ZH-\>EN 换热器术语锁、残留汉字检查及学术英文摘要结构化去 AI 诊断 \+ audit-bilingual / lint-en-abstract CLI，共 13 个子命令，51/51 pytest 全通过，零新增第三方依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2026-12-31\] R07：完成 moonrunnerkc/gemma-witness / RI-SE/dataprov / shah2017/auditwright / ProofAgent-ai/proofagent-harness / zxyasfas/paper\_format\_agent / HoneyMeta/ai-check-skills / cdz-111/docx-skills / alexjungaalto/mlthesis 等 16 个许可仓净室拆解；交付 eng\_deai\_guard\_R07.zip（新增 html\_evidence\_report.py 与 export-report CLI，一键聚合全维 Layer-1 体检、改写前后纯 CSS 字符级 Diff、SHA-256 文件指纹与存证链核验及 Layer-2 官方探针实测/NOT\_MEASURED 诚实标识，零 JS、零外链、严格 XSS 转义、支持 @page A4 打印与 SOURCE\_DATE\_EPOCH 可复现构建，共 14 个子命令，57/57 pytest 全通过，零新增第三方依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2027-01-01\] R08：响应用户最高优先级方向，完成 [ndcorder/outputguard](https://github.com/ndcorder/outputguard)（MIT）、[Mengqi-Lei/texglot](https://github.com/Mengqi-Lei/texglot)（Apache-2.0）、[Kuig/UnifiedAiClient](https://github.com/Kuig/UnifiedAiClient)（MIT）、[vibeeval/deslop](https://github.com/vibeeval/deslop)（MIT）4 仓净室拆解并整合前序暂存的交叉引用审计；交付 eng\_deai\_guard\_R08.zip（新增 auto\_rewriter.py 一键自动降 AI 改写闭环与 crossref\_audit.py 图表公式交叉引用/近重复句审计，支持 DeepSeek/Gemini/OpenAI/Ollama 零依赖对接、--dry-run 预览、--backend local-rules 本地套话清洗、零损校验失败自动带错重试最多 3 次、Fail-Closed 保留原文、断点续跑缓存与一键导出 HTML 对比报告；共 16 个 CLI 子命令，67/67 pytest 全通过，零新增第三方依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2027-01-01\] R09：完成 [pablospe/docx-editor](https://github.com/pablospe/docx-editor)（MIT）、[jwmurray/docxml](https://github.com/jwmurray/docxml)（MIT/Apache-2.0）与 [JSv4/Docxodus](https://github.com/JSv4/Docxodus)（MIT）3 仓净室拆解；交付 eng\_deai\_guard\_R09.zip（新增非破坏性 Word 原生 \<w:comment\> 批注注入引擎 ooxml\_comments.py \+ annotate-docx CLI，支持 python-docx 1.1/1.2 双版本、自动保留导师已有批注、防 Word \~\$ 锁文件竞态门禁与原子落盘；为 auto-rewrite 新增 \--comment-protected 受保护公式/域段批注建议模式与 \--variants N 影分身多候选自动择优；共 17 个 CLI 子命令，71/71 pytest 全通过，零新增第三方依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2027-01-01\] R10：完成 [mantonlove/AIGC-risk-audit](https://github.com/mantonlove/AIGC-risk-audit)（MIT）、[newqqo/grad-thesis-toolkit](https://github.com/newqqo/grad-thesis-toolkit)（MIT）与 [nghqqa/paper-studio](https://github.com/nghqqa/paper-studio)（Apache-2.0）3 仓净室拆解；交付 eng\_deai\_guard\_R10.zip（将 audit-crossrefs 图表公式交叉引用/SEQ-REF 断链/近重复句正式并入 export-report 单页离线 HTML 答辩证据包，并新增 export-report \--annotate-out 一键导出全维 Word 原生 \<w:comment\> 审阅批注副本，不改一字正文、100% 保持 OMML SHA-256 不变性；17 个 CLI 子命令，73/73 pytest 全通过，零新增第三方依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2027-01-02\] R11：完成 [863683348/dsh-plugin-translation](https://github.com/863683348/dsh-plugin-translation)（MIT）、[Vaquill-AI/legal-mt-benchmark](https://github.com/Vaquill-AI/legal-mt-benchmark)（Apache-2.0）、[geyadawang-boop/humanize-writing](https://github.com/geyadawang-boop/humanize-writing)（Apache-2.0）与 [LouisHouse5/docx-formatter](https://github.com/LouisHouse5/docx-formatter)（Apache-2.0）4 仓净室拆解；交付 [eng\_deai\_guard\_R11.zip](https://drive.google.com/file/d/1VC6jN3L5F4OJBS13q_g_mFrDIG8AOgPB/view?usp=drivesdk)（新增 translation\_audit.py 与 audit-translation CLI，支持外文翻译专稿 Li et al., Energies 2025, 18(18): 4955 逐段中英数值、单位、国标/型号、引文/图表公式号硬对齐，39 组换热器/传热流体 EN→ZH 术语锁与全篇一致性，机翻味与半角标点规则扫描，并支持 \--annotate-out 一键挂载非破坏性 Word 原生 \<w:comment\> 审阅批注；共 18 个 CLI 子命令，79/79 pytest 全通过，零新增第三方依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
  * \[2027-01-02\] R12：完成 [thinkst/zippy](https://github.com/thinkst/zippy)（MIT）、[CSlawyer1985/agent-data-gateway](https://github.com/CSlawyer1985/agent-data-gateway)（MIT）与 [Halvani/pdf-essentials](https://github.com/Halvani/pdf-essentials)（Apache-2.0）3 仓净室拆解；交付 [eng\_deai\_guard\_R12.zip](https://drive.google.com/file/d/1OaSJcXzFwP3rwq0uUdB8AF-zpXF13Bic/view?usp=drivesdk)（升级 safe\_report\_parser.py 增加可选 pdfminer.six \>= 20251230 PDF 报告标红直读后端，运行时强制拦截 [CVE-2025-64512](https://security-tracker.debian.org/tracker/CVE-2025-64512) 与 CVE-2025-70559 漏洞旧版本，支持前景文字色彩归一化与底层 LTRect/LTCurve 高亮背景框双通道提取，无缝赋能 parse-report、align-report、compare-canary 及 auto-rewrite；共 18 个 CLI 子命令，84/84 pytest 全通过，零新增必选依赖，并同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)）。  
* **灵感池（供 @llm-council 自由探索）**：  
  * 跨段合窗（300–550 字窗口）防边界飘色拼接策略  
  * 工科英文摘要（Energies 翻译/自写摘要）中式工科平实去 AI 配方  
  * 知网/维普 2027 届新算法动态与 GitHub 新开源检测器持续雷达  
* **外部开源仓库去重清单（累计 86 个许可仓 \+ 18 个避雷仓）**：在 R12 的 84 个基础上新增 [hara-seihun/alpha-normalised-ncd](https://github.com/hara-seihun/alpha-normalised-ncd)（MIT）与 [swaylq/humanize-chinese](https://github.com/swaylq/humanize-chinese)（MIT）；并累计登记 18 个避雷仓（包括 AGPL-3.0 的 akhil-dara/WebCache-Forensic-Analyzer，GPL-3.0 的 luismond/tm2tb、yeager/l10n-lint，无 LICENSE 的 kobaklab/llm-usage-in-pmc、1999XIAOZHANG/chemical-glossary、trpelka/Terminology-consistency-checker、SilverSolver/ai\_boundary\_detection，非 OSI 排他条款的 Dicklesworthstone/ultimate\_bug\_scanner，以及含 CC BY-NC-SA 4.0 \+ AGPL PyMuPDF 的 AmyIvan/humanizer-zh 等）。

## **关联毕设上下文（已从课程设计规划对话同步）**

* **课题与冻结型号**：《年产198000吨煤油冷却器的设计》，优选冻结型号为 BEM800-0.4/0.3-136-4.5/25-4I（液-液显热冷却，设计热负荷 1,541.66 kW，Q345R 壳体/EHA800×10 封头，392 根 φ25×2.5 mm × 4,500 mm 20\# 换热管，4 管程，24 块折流板，总长 5,690 mm，空重 4,517.4 kg，无需膨胀节）。  
* **待降重目标文档**：开题报告.docx、文献综述.docx、毕业设计说明书初稿.docx（以及外文翻译初稿，目标论文 Li et al., Energies 2025, 18(18): 4955）。  
* **必须 100% 保护不被误改的硬性术语与标准号**：GB/T 150.1\~150.4—2024、GB/T 151—2026、NB/T 47022、HG/T 20592、NB/T 47065.1、TSG 21、Gnielinski 关联式、Zick 校核、长理工教字〔2021〕18 号规范（严禁引用教材，保留全部 34 篇已核验参考文献及文内上标编号）。  
* **校内网前置约束**：jwc.cust.edu.cn 公网 403，需连校园网/VPN 确认 2027 届最新 AIGC 检测平台（知网/维普等）与比例红线。

## **待补齐的学校官方约束**

| 约束维度 | 官方标准 / 规范细则 | 当前填报状态 |
| :---- | :---- | :---- |
| 官方 AIGC 检测平台 | 待确认（知网 / 维普 / 万方 / 其他） | 待导师/教务处核实 |
| AIGC 检测合格阈值 | 待确认（如 20% / 30%） | 待导师/教务处核实 |
| 学校 AI 辅助使用申报要求 | 待确认（是否需填写 AI 工具使用声明书或提交提示词记录） | 待导师/教务处核实 |

## **不可妥协的 QA 门禁（每轮必须通过）**

**验收标准（两层检验机制，供 Round 2 议会评审与 Round 3 脚本产出直接对齐）：**

* **第一层（本地自动化零损耗校验）**：所有数值、小数、单位、国标号、型号 BEM800-0.4/0.3-136-4.5/25-4I、引文上标编号、公式及技术限定词 100% 锁定；平台禁用词与标点规则自动扫描通过；影分身变体两两相似度低于 0.78；本地开源检测器仅作下界烟雾测试。  
* **第二层（官方平台小样本 A/B 探针实测）**：从毕业设计说明书初稿中抽取 2,000–3,000 字典型高危段落（综述/原理/结论），先测官方平台基线，再对比单版精修与影分身复测降幅、单段转黑率与工科可读性，实测达标后再全量铺开。

# **1\. 已知基线：AIGCkiller 预研结论**

已核验公开开源仓库 [FuChuanPro/AIGCkiller](https://github.com/FuChuanPro/AIGCkiller)（MIT 协议，技能名 yingfenshen-deai），其核心工程价值提炼如下：

* **平台硬隔离**：将知网（CNKI）与维普（CQVIP / R729）拆分为独立规则库。维普分支基于 430 组样本统计，强调 20–48 字朴素短陈述句，严禁问号、破折号、冒号、分号与咨询黑话；知网分支含 25 条核心规则，主攻拆解多层定语"葡萄串"与密集动宾句，要求正文以 2–3 个关联短分句为主，并鼓励问题式拆解。  
* **脚本护栏闭环**：包含报告解析（extract\_report\_red.py，严格只改标红段）、规则与引文强校验（validate\_rewrites.py，核查禁用词、数值、引文上标及变体相似度低于 0.78）、保真写回（apply\_to\_docx.py，保留样式与原生 OOXML 批注，支持超字数拆卷）以及十保一自动收割（harvest\_winners.py）。  
* **已识别工科适配风险**：知网分支例句库偏经管/社科（作业成本法、制度对策），机械/过程装备论文需专门定制公式、国标、参数与技术限定词保护规则。

# **2\. Round 1：开源项目源码审计与可复用模块清单**

## **2.1 AIGCkiller 核心脚本逐行安全与工科适配审计（2026-12-29）**

审计目标：[FuChuanPro/AIGCkiller](https://github.com/FuChuanPro/AIGCkiller)（main 分支，提交 836cdc0，2026-12-25）。

* **安全性结论（可放心本地运行，需注意两处工程卫生细节）**：全部 4 个 Python 脚本零网络请求、零遥测埋点、零混淆代码，仅依赖 python-docx、lxml、beautifulsoup4、PyMuPDF 4 个主流包；但 extract\_report\_red.py 与 harvest\_winners.py 解压 .zip 报告时直接调用 extractall() 存在 Zip Slip 风险，且 tempfile.mkdtemp() 创建的临时目录未清理（仅限处理官方自下载报告，建议后续打补丁）。  
* **已验证可复用能力**：extract\_report\_red.py 支持维普/知网 HTML 与 PDF 字符级色值解析定位标红段；validate\_rewrites.py 使用标准库 difflib.SequenceMatcher 校验 10 变体两两相似度低于 0.78；apply\_to\_docx.py 实现原生 OOXML 批注注入与超字数拆卷。  
* **工科毕设 5 大高危短板（严禁直接对终稿跑写回脚本）**：  
  * **1\. 销毁公式与上下标排版**：apply\_to\_docx.py 整段删除原 \<w:p\> 后重建纯文本 run，harvest\_winners.py 删除段内全部 run，会直接销毁内嵌 OMML 公式对象（m:oMath）、Word 交叉引用域代码（w:fldChar）、m² 上标、Re/Pr/ΔP 下标及 φ 专用字体。  
  * **2\. 1–2 位工程整数全部漏检**：validate\_rewrites.py 仅校验含小数点、% 或长度 ≥ 3 位的数字，会直接放行 φ25、24 块折流板、4 管程、20\# 钢、10 mm 壁厚等关键小整数被篡改。  
  * **3\. 连续/组合引文漏检**：引文正则仅匹配单个编号（如单个方括号数字），无法识别和保护连续引文（如 1-3、2–4）或组合引文（如 4,5），也不会自动转为上标。  
  * **4\. 不验单位、正负号与参数配对**：仅做数字集合存在性检查，无法发现 ±、℃、W/(m²·K)、MPa/kPa 丢失或数值错配到错误参数。  
  * **5\. 国标破折号与工科标点误伤**：英文模式禁用 — 与 –，会直接误报拦截 GB/T 150.1\~150.4—2024、GB/T 151—2026 及 20–40 °C 温区；维普严格模式禁用冒号和分号，会误伤“式中：”等工科公式说明。

## **2.2 候选开源降 AI / 检测仓库横向审计矩阵（共 8 个仓库，已剔除 10+ 营销引流壳子）**

| 仓库 | Stars / 协议 | 适用范围与形态 | 核心可复用价值 | 缺陷与分级结论 |
| :---- | :---- | :---- | :---- | :---- |
| [JunyangD/ai-write-skill](https://github.com/JunyangD/ai-write-skill) | 0 / MIT | 中英双语；8 个 Python 脚本 \+ Agent Skill | detox\_pipeline.py 双通路加权接口与中文 RoBERTa 调用架构干净 | 无 Word 写回与公式硬校验 → **摘取模块** |
| [ssamba1/untell](https://github.com/ssamba1/untell) | 26 / MIT | 英文为主；完整 Python CLI/MCP 工程 | detectors/ 多引擎抽象与 eval/ 评测 harness | 非中文知网/维普专项，无 docx 写回 → **摘取模块** |
| [free-revalution/AIGC-Detector-Pro](https://github.com/free-revalution/AIGC-Detector-Pro) | 181 / MIT | 中英双语；Prompt Skill \+ docx\_io.py | docx\_io.py 基础 run 级替换与样式提取可作参考 | 无本地检测模型，docx\_io.py 仍缺 oMath/域代码保护 → **摘取模块** |
| [wanlizzm/aigc-deslop](https://github.com/wanlizzm/aigc-deslop) | 2 / MIT | 中文论文；2 个轻脚本 \+ Skill | self\_diagnose.py 中文正则诊断规则清单 | replace\_docx.py 会破坏公式/超链接/脚注 → **摘取模块** |
| [ahans30/Binoculars](https://github.com/ahans30/Binoculars) | 452 / BSD-3-Clause | 英文通用；ICML 2024 官方零样本检测库 | 双 LLM 交叉困惑度比值算法基线 | 2024-05 后停更，双 7B 显存高，中文需换基座重标定 → **摘取模块** |
| [Gx664/AIGC](https://github.com/Gx664/AIGC) | 65 / PolyForm NC 1.0.0 | 中文为主；离线桌面端（含 Linux AppImage） | 集成 8 个本地检测引擎（含中文 v3、GLTR、Fast-DetectGPT、Binoculars） | **仅限个人非商业使用**，含大体积 exe 二进制 → **仅作个人本地烟雾测试参考** |
| [clolckliang/aigc-detector-toolkit](https://github.com/clolckliang/aigc-detector-toolkit) | 6 / 缺失 LICENSE | 中文；Python \+ React \+ 本地权重 | 多适配器架构（fengci / hc3 / binoculars） | README 标 MIT 但缺失 LICENSE 文件，且默认配置疑似含硬编码 API Key → **谨慎参考，禁直接部署** |
| [chi111i/BypassAIGC](https://github.com/chi111i/BypassAIGC) | 2357 / CC BY-NC-SA 4.0 | 中英文；FastAPI \+ 桌面端，面向 GPTZero | 仅桌面包装体验 | 本质为调外部 LLM API 的 Prompt 润色器，无本地检测与 OOXML 保护，非商用协议 → **淘汰** |

## **2.3 2026 知网/维普最新动态与 Linux（RX 6800 16GB / CPU）本地烟雾测试选型**

* **双平台近期大升级**：[维普论文检测系统](https://vims.cqvip.com/) 于 2026-10-20 升级 AIGC 风险测评（并配套对标 GB/T 7714—2025 核验参考文献真实性）；中国知网于 2026-10-24 完成与主流大模型对齐的大规模个人 AIGC 升级。2026 年 11 月权威媒体实测显示，2016 年（AI 问世前）纯人类文章在知网仍测出 24.4%、在维普高达 53.04%，且不同平台间一致性仅 40%–80%，再次印证必须以学校对应平台小样本探针为准，并保留全过程写作证据用于复议申诉。  
* **本地下界烟雾测试推荐（适配 Linux \+ RX 6800 16GB / CPU）**：  
  * 首选轻量模型：[yuchuantian/AIGC\_detector\_zhv3](https://huggingface.co/yuchuantian/AIGC_detector_zhv3)（Apache-2.0，约 409 MB，纯 CPU 即可秒级扫描整篇论文；仅作剥离明显机器模板味的下界初筛，不等同于知网/维普分数）。  
  * 进阶评测基准：[HeraldofLight/C-ReD](https://github.com/HeraldofLight/C-ReD)（ACL 2026 Findings，12.8 万中文样本，可用于校准本地模型误报阈值）；若在 RX 6800 上跑 PyTorch ROCm 需配 HSA\_OVERRIDE\_GFX\_VERSION=10.3.0，双 7B Binoculars 需 4-bit/8-bit 量化。

## **2.4 @llm-council Round 1 议会裁决（5 顾问压力测试）**

* **核心共识**：全网暂无单一开源仓库可直接安全处理含公式/国标的工科 .docx 论文；AIGCkiller 安全性过关且报告解析最强，但写回与校验脚本存在致命工科盲区。  
* **架构拍板（模块化混合栈）**：  
  * **1\. 定位层**：复用 AIGCkiller/extract\_report\_red.py 只读定位官方报告标红段（后续补齐 Zip Slip 校验）。  
  * **2\. 护栏层（下轮核心自研）**：编写工科专用零损耗校验器，强制锁定 1–2 位小整数、物理单位/正负号、GB/T 与 NB/T 完整标准号、连续/组合引文上标，并自动识别跳过含 m:oMath 公式或 w:fldChar 域代码的段落（仅对纯正文段执行自动替换，公式段采用人工对照回填）。  
  * **3\. 校验层**：本地用 yuchuantian/AIGC\_detector\_zhv3 做 0 成本烟雾初筛，最终以 2,000–3,000 字官方平台小样本 A/B 探针为唯一真值，并同步归档 Git/计算书/CAD 过程证据包防误杀申诉。

# **3\. Round 2：工科（机械/过程装备）专用适配与对抗评审**

## **3.1 外部精品开源雷达净室拆解（新增 3 个 MIT 许可仓库，去重池累计 12 个）**

* [nielstron/quantulum3](https://github.com/nielstron/quantulum3)（MIT，152 Stars，v0.12.0）：吸收确定性 span-level 实体定位思路；因其原生偏英文且概率消歧不适合硬校验，本工具采取纯确定性规则。  
* [op7418/Humanizer-zh](https://github.com/op7418/Humanizer-zh)（MIT，25.9k Stars）：吸收“信息保真优先级高于风格规则”、学术/工程术语豁免（如“闭环”“参数”“校核”）及 CI 非零退出码闸门设计。  
* [FZJ-IEK3-VSA/quinex-utils](https://github.com/FZJ-IEK3-VSA/quinex-utils)（MIT）：规避二进制浮点误差与负号区间误算，采用精确归一化字符串多重集合（Counter）比对。

## **3.2 @llm-council 裁决与净室工具包 eng\_deai\_guard\_R02.zip 核心实现**

经 5 顾问压力测试与主席拍板，本轮直接交付可直接本地运行的 Python 工具包（16/16 pytest 对抗测试全部通过）：

* **三层零损耗校验管线（validator.py）**：  
  * **1\. 有序掩码（Shielding）**：按最长优先依次保护国标号（GB/T 150.1\~150.4—2024、GB/T 151—2026、NB/T 47022 等）、型号（BEM800-0.4/0.3-136-4.5/25-4I）、连续/组合引文（1-3、4,5）、管径规格（φ25×2.5 mm）、材料牌号（20\#、Q345R）、科学计数法（1.2×10^4）、温压区间（20–40 ℃）、物理量+复合单位（1,541.66 kW、448.6 W/(m²·K)、±5%）及 1–2 位小整数（4 管程、24 块折流板），同时校验边界限定词（无需膨胀节、小于、满足）。  
  * **2\. 零损耗 Counter 差集比对**：任何缺失、篡改或凭空新增均返回硬错误与退出码 1。  
  * **3\. 掩码后双分支风格扫描**：仅在掩码后的散文上扫描知网/维普/英文摘要规则——彻底消除对国标破折号、温压区间、式中： 冒号及“闭环”等工科术语的误伤。  
* **Word OOXML 安全写回引擎（ooxml\_guard.py）**：扫描 .docx XML，凡包含 m:oMath/m:oMathPara 公式、w:fldChar/w:instrText 域代码、超链接、脚注、图元或非引文上下标（m²、Re）的段落一律标为 PROTECTED\_FORMULA\_OR\_FIELD 并硬拦截；仅对 SAFE\_PROSE 段落执行保样式替换并自动保留组合引文上标（同时修复了 python-docx 1.1+ 的 itertext() 重复文本缺陷）。  
* **本地 3 步开箱命令**：解压 eng\_deai\_guard\_R02.zip 后运行 pip install \-r requirements.txt → PYTHONPATH=. pytest \-v → PYTHONPATH=. python3 \-m eng\_deai\_guard.cli inspect-docx \--docx 毕业设计说明书初稿.docx。

# **4\. Round 3（R03，2026-12-31）冲刺记录：安全报告解析 \+ 零 GPU 跨段节奏指纹 \+ XML 不变性门禁**

## **4.1 外部精品开源雷达与净室拆解**

* **安全解压与报告标红提取（Track A）**：  
  * 拆解 [tenuo-ai/safe\_unzip](https://github.com/tenuo-ai/safe_unzip)（MIT/Apache-2.0，反 Zip Slip、软链接/硬链接绕过、Windows 保留设备名如 CON/PRN/AUX/NUL、流式大小与压缩比阈值保护、TOCTOU 独占文件创建原子写入）。  
  * 拆解 [jsvine/pdfplumber](https://github.com/jsvine/pdfplumber)（MIT，规避 pymupdf/PyMuPDF 的 AGPL-3.0 传染性开源限制，提炼针对 RGB、CMYK、Gray、24-bit Hex 统一色彩归一化与知网/维普红橙高亮识别阈值）。  
  * 拆解 [ossf/python-secure-coding-guide](https://github.com/ossf/python-secure-coding-guide/blob/main/04_neutralization/pyscg-0012/compliant01.py)（MIT，分析其官方防御示例，准确定位其 startswith 路径前缀碰撞脆弱性及缺总字节上限等 4 处缺陷并在净室自研中彻底绕开修复）。  
* **零 GPU 节奏指纹（Track B）**：  
  * 拆解 [tbhb/vale-ai-tells](https://github.com/tbhb/vale-ai-tells)（MIT，提炼句长变异系数 CV \< 0.30 刻画 AI 生成文本句长过于平整的声学节奏缺陷，结合段落级韵律指标过滤）。  
  * 拆解 [k1y0miiii/ru-ai-text-detector](https://github.com/k1y0miiii/ru-ai-text-detector)（MIT，利用移动平均型元比率 MATTR 消除传统 TTR 的文本总长度偏差，严格定位于“辅助复核提示”而非替代官方平台定罪分数）。  
  * 纯概念参考（零代码复用）：拆解 [bahayonghang/academic-writing-skills](https://github.com/bahayonghang/academic-writing-skills)（PolyForm Noncommercial 1.0.0，因非商用协议严禁代码复用，仅吸取连续三段同开头前缀碰撞检测及工科章节导语豁免思路）。

## **4.2 @llm-council 议会终裁与 R03 核心交付（eng\_deai\_guard\_R03.zip）**

经 5 顾问压力测试与闭环验收，R03 形成可独立分发的工程交付包 eng\_deai\_guard\_R03.zip，包含四大核心模块：

* **1\. safe\_report\_parser.py（安全报告解析器）**：实现 Fail-closed 安全解压管道，抵御 Zip Slip 与危险符号链接；精准解析知网与维普查重报告 HTML/ZIP 包中的标红与标橙疑似段落，输出结构化待修段落映射表。  
* **2\. rhythm\_profiler.py（跨段节奏指纹分析器）**：纯 CPU 零 GPU 依赖，基于 300–550 字滑动窗口计算句长变异系数（CV）、MATTR 词汇多样性、连续三段同前缀模式检测，并对工科章节概括导语与参数列举提供正规豁免。  
* **3\. ooxml\_guard.py 强化（写后 XML 不变性门禁）**：增加基于原子临时目录的写盘机制，并引入 verify\_xml\_invariance() 对文档内部 XML 进行 SHA-256 校验，严密断言全部 \<m:oMath\>/\<m:oMathPara\> 真实公式、\<w:fldChar\>/\<w:instrText\> 交叉引用域代码、嵌入图片、脚注以及非引文上下标（如 m²、Re）在写回前后 100% 字节不变。  
* **4\. SKILL\_ENG\_THESIS\_DEAI.md 与开箱 CLI**：固化知网、维普、英文摘要三分支规则与 BEM800-0.4/0.3-136-4.5/25-4I 真实工科参数红线清单；CLI 新增 parse-report 与 rhythm-check 子命令，形成开箱即用工作流。

## **4.3 工科 QA 自检结果与诚实边界**

* **全量回归对抗测试**：运行 PYTHONPATH=. pytest \-v 全部 29/29 项测试顺利通过，全面覆盖 Zip Slip 穿透、符号链接、Windows 保留文件名、流式越界拦截、色彩归一化色差比对、OMML 公式篡改捕获、均匀 AI 韵律节奏检测及煤油冷却器多维工程参数实测对抗。  
* **诚实边界与两层原则**：本工具包所有本地校验、指纹扫描与下界初筛仅定位于 Layer 1 本地防误改护栏与预筛预警，绝不等同于知网或维普官方最终打分；对全篇毕业设计终稿实施大规模修改前，仍必须抽取 2,000–3,000 字典型段落执行官方平台 A/B Canary 小样本探针校准。

# **5\. Round 4（R04，2026-12-31）冲刺记录：报告-段落模糊对齐 \+ 分章 A/B 官方探针 \+ SHA-256 哈希链存证**

## **5.1 外部精品开源雷达与净室拆解（Track A & Track B 并行）**

* **报告模糊对齐与防篡改存证（Track A）**：  
  * 拆解 [tanyaqiongcode/paperlens](https://github.com/tanyaqiongcode/paperlens)（MIT，8-char 中文切片 \+ IDF 加权包含度对齐公式 min(containment, 0.5 \+ 0.5 \* idf\_cov)，有效屏蔽“综上所述/研究表明”等套话误匹配）。  
  * 拆解 [rajfirke/provena](https://github.com/rajfirke/provena)（Apache-2.0，零依赖 SHA-256 哈希链审计账本、“拦截先落盘”语义与写锁内重读尾哈希防分叉）。  
* **本地中文检测器校准实证（Track B）**：  
  * 拆解 [Mikasa91126/CQUT-AI-Detect](https://github.com/Mikasa91126/CQUT-AI-Detect)（MIT）与 [mokawa3018-ctrl/chinese-aigc-text-detector](https://github.com/mokawa3018-ctrl/chinese-aigc-text-detector)（Apache-2.0）对 [yuchuantian/AIGC\_detector\_zhv3](https://huggingface.co/yuchuantian/AIGC_detector_zhv3)（Apache-2.0）的实测：在高密度客观中文（百科 baike 25.00%、问答 nlpcc\_dbqa 38.89%）上 OOD 人类误报率极高，且与商业平台句子级 Spearman 相关性仅 0.246——强力印证不可盲信本地模型分数，必须坚持官方 2,000–3,000 字小样本 A/B 探针作为 Layer 2 真值。

## **5.2 @llm-council 议会裁决与 R04 核心交付（eng\_deai\_guard\_R04.zip）**

* **议会决策**：议会否决了优先封装高误报本地大模型检测器的方案，拍板打通“报告解析 → 段落对齐 → 2,000–3,000 字分章 A/B 探针 → 安全写回 → 哈希链存证”完整工程闭环。  
* **eng\_deai\_guard/canary\_and\_align.py**：实现 align\_report\_to\_docx（自动区分 AUTO\_REWRITE\_CANDIDATE 与含 OMML/域代码的 MANUAL\_REVIEW\_PROTECTED）、build\_canary\_sample / extract\_paired\_canary（分章均衡 2,000–3,000 字纯正文探针与改写后同段落配对抽取）、compare\_canary\_reports（量化 Layer 2 官方转黑率与字数降幅）。  
* **eng\_deai\_guard/provenance.py**：纯标准库 SHA-256 哈希链 JSONL 存证账本，接入 safe-apply \--audit-log 与 verify-audit，完整记录每一次被阻断的参数篡改与公式保护事件。

## **5.3 工科 QA 自检结果**

* **回归测试与依赖收敛**：全量回归测试 PYTHONPATH=. pytest \-v 达到 34/34 通过（耗时 0.70s），零新增第三方依赖。

# **6\. Round 5（R05，2026-12-31）冲刺记录：全稿表文数值一致性 \+ GB/T 7714-2025 引文与禁引教材守卫**

## **6.1 外部精品开源雷达与净室拆解（Track A & Track B 并行）**

* **Word \<w:tbl\> 复杂表格解析与表文一致性（Track A）**：  
  * 拆解 [mwilliamson/python-mammoth](https://github.com/mwilliamson/python-mammoth)（BSD-2-Clause，直接遍历原生 \<w:tbl\>/\<w:tr\>/\<w:tc\> 节点映射 w:gridSpan/w:vMerge，彻底规避 python-docx Row.cells 合并单元格重复读取缺陷）与 [dvdsosa/scientific-writing-skills](https://github.com/dvdsosa/scientific-writing-skills)（MIT，确定性 numeric\_consistency.py 跨章节数值一致性审计）。  
* **GB/T 7714 引文与文献完整性（Track B）**：  
  * 拆解 [zxyasfas/gbt7714\_check](https://github.com/zxyasfas/gbt7714_check)（MIT，零依赖 .docx 上标 \[n\] 提取、GB/T 7714-2015/2025 双标准类型码含 \[PP\] 预印本及续行合并）与 [kkk431/citeguard-cn](https://github.com/kkk431/citeguard-cn)（Apache-2.0，GB/T 7714-2025 核验与引文链检查架构）。

## **6.2 @llm-council 议会裁决与 R05 核心交付（eng\_deai\_guard\_R05.zip）**

* **议会决策**：议会将工具链从“单段防翻车”跃升至“全稿工科结构不变量门禁”，零新增第三方依赖交付两大模块：  
* **eng\_deai\_guard/table\_prose\_audit.py**：原生 OOXML \<w:tbl\> 逻辑网格解析器（支持 gridSpan/vMerge/gridBefore 与表头/独立单位列自动提取）+ 表文数值与单位矛盾核查（精准拦截 136.08 m² → 136.8 m²、33.46 kPa → MPa、24 → 20 块 等跨表文打架）。  
* **eng\_deai\_guard/citation\_audit.py**：正文 \[1\]/\[1-3\]/\[4,5\] 上标引文展开与「参考文献」一对一核验（悬空引文 ERROR、孤立文献 WARNING、连续编号、GB/T 7714-2025 标识检查、支持 \--expected-count 34 与本科毕设禁引教材 \[M\] 红线硬阻断）。

## **6.3 工科 QA 自检结果**

* **回归测试与功能集成**：全量回归测试 PYTHONPATH=. pytest \-v 达到 41/41 通过（耗时 1.28s），CLI 扩充至 11 个子命令，零新增第三方依赖。

# **7\. Round 6（R06，2026-12-31）冲刺记录：中英双语术语锁与学术英文摘要结构化去 AI 审计**

## **7.1 外部精品开源雷达与净室拆解（Track A & Track B 并行）**

* **双语术语锁与英文摘要去 AI（Track A）**：  
  * 拆解 [GongfaChen/back-translate-refinement](https://github.com/GongfaChen/back-translate-refinement)（MIT，有序掩码、全角归一化、单向 ZH-\>EN 术语锁防英文代词误报与残留汉字拦截）、[jman4162/slopscore](https://github.com/jman4162/slopscore)（MIT，academic 配置、\<100 词弃权门禁与 ESL 公平提示）、[tae898/de-llm](https://github.com/tae898/de-llm)（MIT，2019–2026 实证句尾 \-ing 分词与系动词回避权重高于过时词汇）及 [berenslab/llm-excess-vocab](https://github.com/berenslab/llm-excess-vocab)（MIT，严格只用 style 词表剔除 content 实词）。  
* **静态 HTML 审阅包与滑窗/PDF 解析储备（Track B）**：  
  * 拆解 [jaseg/wsdiff](https://github.com/jaseg/wsdiff)（MIT，纯 CSS 响应式 diff \+ 无 JS 折叠 \+ @media print，为 R07 铺路）、[lynote-ai/ai-text-detector](https://github.com/lynote-ai/ai-text-detector)（MIT，零依赖多信号向量与 zlib 压缩率）与 [pdfminer/pdfminer.six](https://github.com/pdfminer/pdfminer.six)（MIT，明确锁定 \>=20260107 修复 CVE-2025-64512）。

## **7.2 @llm-council 议会裁决与 R06 核心交付（eng\_deai\_guard\_R06.zip）**

* **议会决策**：议会拍板优先补齐最后两类未防护文档（中英文摘要 \+ 外文翻译 Li et al., Energies 2025, 18(18): 4955），待全部 13 项审计能力齐备后于 R07 统一聚合为单页静态 HTML 答辩证据包。  
* **eng\_deai\_guard/bilingual\_audit.py**：实现有序掩码 \+ 全角/千分位/科学计数法等价归一化跨语种数值与国标号（GB/T 150.1\~150.4—2024、GB/T 151—2026、TSG 21、BEM800-0.4/0.3-136-4.5/25-4I）对齐、内置换热器/过程装备单向 ZH-\>EN 术语锁（支持 JSON 扩展与复数匹配）、残留汉字与 EN/ZH 词字比检查，以及学术英文摘要结构化去 AI 诊断（\<100 词自动弃权，严格界定为 Layer 1 风格提示而非原创性裁决）。

## **7.3 工科 QA 自检结果**

* **全量回归测试与归档**：全量回归测试 PYTHONPATH=. pytest \-v 达到 51/51 通过（耗时 1.11s），CLI 扩充至 13 个子命令，零新增第三方依赖；工具包已同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)。

# **8\. Round 7（R07，2026-12-31）冲刺记录：单页离线 A4 可打印静态 HTML 审阅与答辩证据包导出器**

## **8.1 外部精品开源雷达与净室拆解（Track A & Track B 并行）**

* **静态 HTML 离线证据包（Track A）**：  
  * 拆解 [moonrunnerkc/gemma-witness](https://github.com/moonrunnerkc/gemma-witness)（MIT，CI 强制零外链/零 fetch/XHR/importScripts、SHA-256 清单、SOURCE\_DATE\_EPOCH 可复现构建与核验边界声明）、[RI-SE/dataprov](https://github.com/RI-SE/dataprov)（MIT，v3.3.0 2026-10 修复报告 HTML 注入漏洞教训——全量动态字段必须 html.escape）、[ProofAgent-ai/proofagent-harness](https://github.com/ProofAgent-ai/proofagent-harness)（Apache-2.0，诚实区分 PASS/FAIL/NOT\_MEASURED）。  
* **中文论文图表编号与非破坏性质检储备（Track B）**：  
  * 拆解 [zxyasfas/paper\_format\_agent](https://github.com/zxyasfas/paper_format_agent)（MIT，正文指纹不变量门禁）、[HoneyMeta/ai-check-skills](https://github.com/HoneyMeta/ai-check-skills)（MIT，internalRepetition 内部重复句检测与非破坏性 Word 批注标注）及 [cdz-111/docx-skills](https://github.com/cdz-111/docx-skills)（MIT，图表编号与交叉引用定稿门禁），为 R08 铺路。

## **8.2 @llm-council 议会裁决与 R07 核心交付（eng\_deai\_guard\_R07.zip）**

* **议会终裁**：前 6 轮已齐备 13 项底层审计能力，本轮优先打通「一键体检 \+ 审阅交付 \+ 答辩申诉存证」最后一公里，交付 eng\_deai\_guard/html\_evidence\_report.py 与 export-report CLI 命令（共 14 个子命令，零新增第三方依赖）。  
* **核心能力**：单命令自动串联 OOXML 公式保护盘点、\<w:tbl\> 表文一致性、GB/T 7714-2025 引文与禁引教材 \[M\]、中英文摘要双语数值/术语锁、英文摘要去 AI 初筛与跨段节奏指纹，可选挂载改写前后纯 CSS 字符级 Diff、SHA-256 哈希链账本与 Layer-2 官方 Canary JSON；零 JS、零外链、支持暗/亮模式与 @page A4 打印排版，未测 Layer-2 诚实标注 NOT\_MEASURED。

## **8.3 工科 QA 自检结果**

* **全量回归测试与归档**：全量回归测试 PYTHONPATH=. pytest \-v 达到 57/57 通过（耗时 1.86s），覆盖 BEM800 全要素模拟毕设、零外链/零 JS 断言、XSS 载荷转义测试与 SOURCE\_DATE\_EPOCH 确定性复现；工具包已同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)。

# **9\. Round 8（R08，2027-01-01）冲刺记录：一键自动降 AI 改写闭环（auto-rewrite）+ 图表公式交叉引用审计**

## **9.1 外部精品开源雷达与净室拆解（新增 4 个许可仓，去重池累计 71 个）**

* [ndcorder/outputguard](https://github.com/ndcorder/outputguard)（MIT）：吸收 guarded\_generate \+ retry\_prompt(raw, errors) 结构化报错回灌重试模式。  
* [Mengqi-Lei/texglot](https://github.com/Mengqi-Lei/texglot)（Apache-2.0）：吸收受保护学术元素跳过、重试耗尽 Fail-Closed 保留原文与哈希缓存断点续跑机制。  
* [Kuig/UnifiedAiClient](https://github.com/Kuig/UnifiedAiClient)（MIT）：吸收纯标准库 urllib.request 零依赖对接 OpenAI 兼容端点与本地 Ollama 架构。  
* [vibeeval/deslop](https://github.com/vibeeval/deslop)（MIT）：吸收“诊断 → 改写 → 零依赖确定性门禁”两阶段闭环。

## **9.2 @llm-council 议会裁决与 R08 核心交付（eng\_deai\_guard\_R08.zip）**

* **交付 auto\_rewriter.py 与 auto-rewrite CLI**：仅改写 SAFE\_PROSE 正文段（自动排除 OMML 公式、Word 域代码、标题、图表题注与参考文献），支持知网/维普报告模式与无报告独立扫描模式，自动清洗 \<think\> 推理标签/代码块/客套前缀，每段必过 validator.py 零损校验并在漂移时带错自动重试（最多 3 次，失败则保留原文），支持 \--cache 断点续跑、--audit-log 存证与 \--report-html 一键生成前后逐字对比证据包。  
* **同步合入 crossref\_audit.py 与 audit-crossrefs CLI**：核查图/表/公式编号跳号与重复、悬空交叉引用、Word SEQ/REF 断链错误串与跨段近重复句。

## **9.3 工科 QA 自检结果**

* **回归测试与工程指标**：运行 PYTHONPATH=. pytest \-v 全部 67/67 通过（耗时 2.51s），零新增第三方依赖；覆盖 BEM800 煤油冷却器真实参数自愈重试、永久篡改 Fail-Closed 兜底、OMML/域代码 SHA-256 XML 不变性、缓存续跑与 CLI 端到端测试。

# **10\. Round 9（R09，2027-01-01）冲刺记录：非破坏性 Word 批注注入 \+ 影分身多候选择优**

## **10.1 外部精品开源雷达与净室拆解（新增 3 个许可仓，去重池累计 74 个）**

* [pablospe/docx-editor](https://github.com/pablospe/docx-editor)（MIT）：吸收 Microsoft Word \~\$ 锁文件冲突检测（DocumentOpenError）与同目录临时文件原子重命名落盘机制。  
* [jwmurray/docxml](https://github.com/jwmurray/docxml)（MIT/Apache-2.0）：吸收未修改 OOXML 部件字节级无损透传架构。  
* [JSv4/Docxodus](https://github.com/JSv4/Docxodus)（MIT）：吸收非破坏性 Word 批注叠加与正文零触碰思路。

## **10.2 @llm-council 议会裁决与 R09 核心交付（eng\_deai\_guard\_R09.zip）**

* **交付 ooxml\_comments.py 与 annotate-docx CLI**：不依赖 python-docx 1.2 新 API，直接维护 ECMA-376 word/comments.xml、\[Content\_Types\].xml 与 document.xml.rels，仅在段落边界插入 commentRangeStart/End，100% 保留导师原有批注与 OMML 公式/域代码 SHA-256 XML 不变性。  
* **升级 auto-rewrite**：新增 \--comment-protected（对含公式/域代码而被跳过的段落自动生成零损参考改写并挂载 Word 审阅批注）与 \--variants N（影分身多候选独立校验，先按风格告警最少、句长变异系数 CV 更高、去 AI 新鲜度更高排序，再按相似度 \< 0.78 过滤择优）。

## **10.3 工科 QA 自检结果**

* **回归测试与工程指标**：运行 PYTHONPATH=. pytest \-v 全部 71/71 通过（耗时 2.66s），零新增第三方依赖；覆盖导师已有批注保留、OMML/域代码批注前后 SHA-256 零变化、\~\$ 锁文件拦截、3 候选排序择优与 CLI 端到端测试。

# **11\. Round 10（R10，2027-01-01）冲刺记录：全维答辩证据包合拢 \+ 一键导出 Word 审阅批注副本**

## **11.1 外部精品开源雷达与净室拆解（新增 3 个许可仓，去重池累计 77 个）**

* [mantonlove/AIGC-risk-audit](https://github.com/mantonlove/AIGC-risk-audit)（MIT）：吸收中文论文 AIGC 争议审计、事实锚定与作者过程存证申诉框架，并印证脱离实测与结构改写的单点“降 AI 技巧”并不可靠。  
* [newqqo/grad-thesis-toolkit](https://github.com/newqqo/grad-thesis-toolkit)（MIT）：吸收纯 Python DOCX 优先的毕业论文一体化审计组织方式。  
* [nghqqa/paper-studio](https://github.com/nghqqa/paper-studio)（Apache-2.0）：吸收学术写作预检门禁与“绝不静默覆盖原稿”的工程原则。

## **11.2 @llm-council 议会裁决与 R10 核心交付（eng\_deai\_guard\_R10.zip）**

* **合拢 7 项 Layer-1 硬审计**：将 crossref\_audit 正式接入 collect\_full\_audit\_bundle 与 render\_html\_evidence\_report，所有动态字段严格 html.escape 防 XSS，并纳入综合健康分计算。  
* **新增 build\_audit\_comments\_map 与 export-report \--annotate-out \<review.docx\>**：将全维检出的表文冲突、引文违规、交叉引用断链与节奏指纹预警按段落索引直接挂载为原生 Word 审阅批注，与离线 A4 HTML 证据包双通道一次交付。

## **11.3 工科 QA 自检结果**

* **回归测试与工程指标**：运行 PYTHONPATH=. pytest \-v 全部 73/73 通过（耗时 3.42s），零新增第三方依赖；覆盖断链错误串/悬空图号渲染、XSS 注入转义、批注后 OMML SHA-256 零变化与 CLI 端到端测试。

# **12\. Round 11（R11，2027-01-02）冲刺记录：外文翻译专稿逐段中英对齐 \+ 术语锁与去机翻味校对**

## **12.1 外部精品开源雷达与净室拆解（新增 4 个许可仓，累计 81 个许可仓 \+ 18 个避雷仓）**

* [863683348/dsh-plugin-translation](https://github.com/863683348/dsh-plugin-translation)（MIT）：吸收逐段源-译文数值/单位/长度比质检与跨段术语一致性校验模式。  
* [Vaquill-AI/legal-mt-benchmark](https://github.com/Vaquill-AI/legal-mt-benchmark)（Apache-2.0）：吸收篇章级统一术语译法约束与引文/图表公式号逐字保真准则。  
* [geyadawang-boop/humanize-writing](https://github.com/geyadawang-boop/humanize-writing)（Apache-2.0）：吸收纯标准库中文“翻译腔/机翻味”句法形态检测思路。  
* [LouisHouse5/docx-formatter](https://github.com/LouisHouse5/docx-formatter)（Apache-2.0）：吸收中文正文混入英文半角标点检测机制。

## **12.2 @llm-council 议会裁决与 R11 核心交付（eng\_deai\_guard\_R11.zip）**

* **交付 eng\_deai\_guard/translation\_audit.py 与 audit-translation CLI**：针对外文翻译专稿（Li et al., Energies 2025, 18(18): 4955），支持 .docx/.txt 逐段英→中数值、物理单位、国标/型号/牌号、引文编号（\[1, 2\]）与图/表/公式号（Fig. 2.1 ↔ 图 2-1、Eq. (4) ↔ 式（4））硬对齐；内置 39 组换热器/传热流体 EN→ZH 术语锁（严防 baffle \-\> 挡板、fouling resistance \-\> 污垢阻力、tubesheet \-\> 管片 等误译）与篇章级跨段术语译法一致性检测；内置中文机翻味/翻译腔与英文半角标点规则扫描。  
* **支持 \--annotate-out \<review.docx\> 审阅批注无损挂载**：支持将外文翻译逐段诊断直接输出为非破坏性 Word 原生 \<w:comment\> 批注副本，100% 保护 \<m:oMath\> 公式与 \<w:fldChar\> 域代码的 SHA-256 XML 字节不变性；交付包 [eng\_deai\_guard\_R11.zip](https://drive.google.com/file/d/1VC6jN3L5F4OJBS13q_g_mFrDIG8AOgPB/view?usp=drivesdk) 同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)。

## **12.3 工科 QA 自检结果**

* **回归测试与工程指标**：运行 PYTHONPATH=. pytest \-v 全部 79/79 通过（耗时 3.25s），零新增第三方依赖；覆盖中英段落数量不对齐容错、跨语种数值与引文编号硬校验、39 组换热器术语锁违规拦截、机翻长修饰成分捕获、批注注入前后 OMML 公式 SHA-256 XML 不变性以及 CLI 端到端测试。

# **13\. Round 12（R12，2027-01-02）冲刺记录：PDF 报告标红直读后端 \+ CVE 安全门禁与全链路赋能**

## **13.1 外部精品开源雷达与净室拆解（新增 3 个许可仓，累计 84 个许可仓 \+ 18 个避雷仓）**

* [thinkst/zippy](https://github.com/thinkst/zippy)（MIT）：吸收基于 zlib/lzma 压缩率快速识别高重复 AI 文本与爆裂度特征的思路（纳入 R13 跨段合窗抗漂移增强）。  
* [CSlawyer1985/agent-data-gateway](https://github.com/CSlawyer1985/agent-data-gateway)（MIT）：吸收本地优先 PDF/Office/压缩包安全摄取、完整性核验与专有格式显式降级提示设计。  
* [Halvani/pdf-essentials](https://github.com/Halvani/pdf-essentials)（Apache-2.0）：吸收 PDF 彩色高亮文本与底层高亮背景框提取架构。

## **13.2 @llm-council 议会裁决与 R12 核心交付（eng\_deai\_guard\_R12.zip）**

* **升级 eng\_deai\_guard/safe\_report\_parser.py**：新增 parse\_pdf\_report() 与 check\_pdfminer\_version()，延迟按需导入可选 pdfminer.six \>= 20251230，运行时强制拦截未修补 [CVE-2025-64512](https://security-tracker.debian.org/tracker/CVE-2025-64512) 与后续 CVE-2025-70559 的旧版本；实现双通道提取 PDF 前景红/橙文字（RGB/CMYK/Gray 统一色彩空间归一化）与底层红/粉/橙色高亮矩形（LTRect/LTCurve 空间覆盖几何相交分析）。  
* **全链路无缝赋能既有主干流水线**：parse-report、align-report、compare-canary 与 auto-rewrite \--report 全部原生支持独立 .pdf 及仅含 .pdf 的 .zip 查重报告归档；交付包 [eng\_deai\_guard\_R12.zip](https://drive.google.com/file/d/1OaSJcXzFwP3rwq0uUdB8AF-zpXF13Bic/view?usp=drivesdk) 同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)。

## **13.3 工科 QA 自检结果**

* **回归测试与工程指标**：运行 PYTHONPATH=. pytest \-v 全部 84/84 通过（耗时 3.24s），核心零新增必选依赖；全面覆盖 PDF 标红/高亮背景框提取、旧版本 CVE 安全门禁断言拦截、无 pdfminer 环境优雅降级提示，以及全套 CLI 端到端回归测试。

# **14\. Round 13（R13，2027-01-02）冲刺记录：跨段合窗抗漂移边界检测 \+ 隐藏不可见字符体检**

## **14.1 外部精品开源雷达与净室拆解（新增 2 个许可仓，累计 86 个许可仓 \+ 18 个避雷仓）**

* [hara-seihun/alpha-normalised-ncd](https://github.com/hara-seihun/alpha-normalised-ncd)（MIT）：吸收基于 Python 标准库 zlib.compress(data, level=9) 的对称归一化压缩距离公式 NCD(x, y) \= (min(C(x+y), C(y+x)) \- min(C(x), C(y))) / max(C(x), C(y))，用于零依赖度量相邻 300–550 字跨段窗口之间的结构同构度与风格突变边界。  
* [swaylq/humanize-chinese](https://github.com/swaylq/humanize-chinese)（MIT）：吸收纯 Python 零外部依赖的中文 AI 特征与隐藏水印检查思路，特别吸收“零宽字符（U+200B/U+200C/U+200D/U+FEFF）与易混同形字体检”护栏（明确区分可清除的不可见字符污染与不可声称能删的采样水印）。

## **14.2 @llm-council 议会裁决与 R13 核心交付（eng\_deai\_guard\_R13.zip）**

* **升级 eng\_deai\_guard/rhythm\_profiler.py 落地核心实现**：新增 compute\_zlib\_ratio\_utf8()（针对 300–550 字窗口计算 UTF-8 zlib 压缩率，\< 0.42 预警）、symmetric\_ncd()（相邻滑窗对称归一化压缩距离 \< 0.58 结构同构预警 \+ Δzlib \>= 0.14 拼接断层预警）与 audit\_invisible\_chars()（零宽空格 U+200B、零宽连接符 U+200C/U+200D、字节顺序标记 BOM U+FEFF、软连字符 U+00AD 及方向控制符全面体检）。  
* **全链路预警联动与交付归档**：全部新预警已无缝接入 rhythm-check、export-report 单页离线 HTML 证据包与 \--annotate-out 原生 Word \<w:comment\> 审阅批注副本；交付包 [eng\_deai\_guard\_R13.zip](https://drive.google.com/file/d/1dk010WdShVmNmpnYfzFzllWUboASJlsJ/view?usp=drivesdk) 同步归档至 Google Drive 专属文件夹 [工科降AI Casual科研实验室](https://drive.google.com/drive/folders/1fwV1ZJicZ4afKgwyCt_FZnfmcdmmKgQj)。

## **14.3 工科 QA 自检结果**

* **回归测试与工程指标**：运行 PYTHONPATH=. pytest \-v 全部 88/88 通过（耗时 3.55s），核心零新增依赖；覆盖 UTF-8 zlib 压缩率基准校准、相邻跨段对称 NCD 边界断层检测、零宽与不可见字符精准拦截定位、HTML 报告离线渲染及原生批注注入端到端验证。

# **15\. 每周雷达更新日志**

（由周度条件雷达按时间倒序追加，仅记录知网/维普算法实质更新或高价值新开源项目。）

* **\[2027-01-01\] R08 雷达日志：Word 图表/公式交叉引用断链排查、多阶近重复比对与原生批注无损挂载**  
  * 拆解 [ndl303/sphinx2word](https://github.com/ndl303/sphinx2word)（MIT，2026-12 更新，提取 Word SEQ/REF 域结构解析，精准排查“错误！未找到引用源 / Error\! Reference source not found”断链特征与交叉引用书签映射）、[yfyang86/tex2word](https://github.com/yfyang86/tex2word)（MIT，规范中文环境 SEQ 图/表/式序号域与章节绑定编号生成逻辑）、[CasualOffice/opendoc](https://github.com/CasualOffice/opendoc)（Apache-2.0，面向学术文档的轻量 OpenXML 域与批注解析）及 [seomoz/simhash-py](https://github.com/seomoz/simhash-py)（MIT，吸取 64-bit 汉明距离两阶段近重复快速检出机制）；结合 python-docx 1.2.0 原生 doc.add\_comment API，支撑将审计问题以原生 \<w:comment\> 形式安全标注于审阅副本，实现正文零破坏与全维可追溯。