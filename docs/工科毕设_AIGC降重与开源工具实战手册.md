# **工科毕设 AIGC 降重与开源工具实战手册**

# **0\. 项目目标与冲刺进度看板**

* **核心目标**：在不重复造轮子的前提下，审计并整合全网优质开源降 AI 与校验工具，形成一套针对机械工程 / 过程装备本科毕业设计、可直接上手执行的降 AI 工作流与专属技能配置。  
* **核心原则**：系统 A（真实工程计算、CAD/CAE、国标与参考文献证据链）与系统 B（AIGC 风格去模板与降重适配）严格解耦，绝不以篡改工程事实、数据、公式或限定词为代价降低 AI 率。

## **Casual 科研实验室 · 研发看板（自主维护）**

**Casual 科研实验室 · 研发看板（更新于 2026-12-31（R05 已完成））：**

* **下一轮候选（Backlog）**：  
  * 中英双语术语锁定与外文翻译一致性校验器（锚定 Li et al., Energies 2025, 18(18): 4955 与中英文摘要）  
  * 单页静态 HTML 审阅报告与答辩证据包导出器（汇总全稿体检、探针对比与哈希链存证）  
  * 为 safe\_report\_parser.py 增加可选 pdfplumber（MIT）PDF 报告标红直读后端  
  * 跨段合窗（300–550 字）抗漂移边界检测与分段改写助手  
* **已完成**：  
  * \[2026-12-27\] FuChuanPro/AIGCkiller 公开仓库架构与知网/维普双分支核心规则预研  
  * \[2026-12-27\] 煤油冷却器毕设（BEM800-0.4/0.3-136-4.5/25-4I）核心参数、国标号与 34 篇文献红线同步  
  * \[2026-12-29\] Round 1：AIGCkiller 全套脚本逐行源码安全审计 \+ 8 个候选开源降 AI/检测仓库横向对比 \+ 2026 知网/维普升级动态与 RX 6800 本地烟雾测试选型（经 @llm-council 议会裁决）  
  * \[2026-12-30\] Round 2：净室拆解 quantulum3 / Humanizer-zh / quinex-utils \+ 交付可运行 Python 工具包 eng\_deai\_guard\_R02.zip（工科零损耗校验器 \+ OMML/域代码安全写回引擎 \+ CLI \+ 16/16 pytest 对抗回归全通过）  
  * \[2026-12-31\] R03：完成安全解压/报告标红解析与零 GPU 节奏指纹净室拆解；交付 eng\_deai\_guard\_R03.zip（新增 safe\_report\_parser.py、rhythm\_profiler.py、ooxml\_guard 写后 SHA-256 XML 不变性门禁、SKILL\_ENG\_THESIS\_DEAI.md 与 parse-report / rhythm-check CLI，29/29 pytest 全通过）  
  * \[2026-12-31\] R04：完成 paperlens / provena / CQUT-AI-Detect / chinese-aigc-text-detector 等 6 仓净室拆解；交付 eng\_deai\_guard\_R04.zip（新增 canary\_and\_align.py 报告-段落模糊对齐 \+ 分章 2,000–3,000 字 A/B Canary 探针抽样/配对/官方降幅对比、provenance.py 纯标准库 SHA-256 哈希链存证与拦截先落盘、4 个新 CLI 子命令，34/34 pytest 全通过，零新增第三方依赖）。  
  * \[2026-12-31\] R05：完成 python-mammoth / scientific-writing-skills / gbt7714\_check / citeguard-cn 等 5 仓净室拆解；交付 eng\_deai\_guard\_R05.zip（新增 table\_prose\_audit.py 原生 \<w:tbl\> 合并单元格解析与表文数值/单位一致性核查、citation\_audit.py GB/T 7714-2025 引文一对一核验与禁引教材 \[M\] 红线守卫、audit-tables / audit-citations CLI，41/41 pytest 全通过，零新增第三方依赖）。  
* **灵感池（供 @llm-council 自由探索）**：  
  * 跨段合窗（300–550 字窗口）防边界飘色拼接策略  
  * 工科英文摘要（Energies 翻译/自写摘要）中式工科平实去 AI 配方  
  * 知网/维普 2027 届新算法动态与 GitHub 新开源检测器持续雷达  
* **外部开源仓库去重清单（共 33 个已审计仓库）**：在 R04 的 28 个基础上新增 [mwilliamson/python-mammoth](https://github.com/mwilliamson/python-mammoth)（BSD-2-Clause）、[dvdsosa/scientific-writing-skills](https://github.com/dvdsosa/scientific-writing-skills)（MIT）、[KalarisLabs/research-agent-skills](https://github.com/kalarislabs/research-agent-skills)（MIT）、[zxyasfas/gbt7714\_check](https://github.com/zxyasfas/gbt7714_check)（MIT）、[kkk431/citeguard-cn](https://github.com/kkk431/citeguard-cn)（Apache-2.0）及 [markrussinovich/refchecker](https://github.com/markrussinovich/refchecker)（MIT）；并追加避雷登记：GPL-3.0 的 hplisiecki/statcheck\_python、MicheleNuijten/statcheck 及许可冲突的 redleafnew/Chinese-STD-GB-T-7714-related-csl。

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

# **7\. 每周雷达更新日志**

（由周度条件雷达按时间倒序追加，仅记录知网/维普算法实质更新或高价值新开源项目。）