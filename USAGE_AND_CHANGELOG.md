# eng_deai_guard R13 使用指南与变更日志

锚定课题：《年产198000吨煤油冷却器的设计》（`BEM800-0.4/0.3-136-4.5/25-4I`）及外文翻译专稿（*Li et al., Energies 2025, 18(18): 4955*）  
发布日期：2027-01-02 | 测试状态：**88/88 `pytest` 全通过** | 第三方依赖：核心零新增（纯 Python 标准库 `zlib` + 既有依赖）

## R13 核心新增能力（18 个 CLI 子命令，跨段合窗抗漂移与隐藏水印体检全量合入）

### 1. `rhythm_profiler.py` 升级：跨段合窗（300–550 字）抗漂移边界检测 + 隐藏不可见字符体检
- **UTF-8 中文校准 `zlib` 压缩率（`compute_zlib_ratio_utf8`）**：基于 `zlib.compress(..., level=9)` 度量每个 300–550 字中文窗口的信息压缩率；低于 `0.42` 自动预警高模板化、低信息熵的 AI 味段落。
- **相邻滑窗对称归一化压缩距离（`symmetric_ncd`）**：计算相邻窗口之间的对称 $\mathrm{NCD}(x,y) = (\min(C(xy), C(yx)) - \min(C(x), C(y))) / \max(C(x), C(y))$ 与压缩率差分 $\Delta\mathrm{zlib}$，自动揪出连续复用相同模板句式（`NCD < 0.58`）以及“手写段与 AI 段拼接断层”（`Δzlib >= 0.14`）的跨段边界漂移。
- **隐藏零宽字符 / 不可见字符体检（`audit_invisible_chars`）**：扫描正文各段中的零宽空格（`U+200B`）、零宽连接/非连接符（`U+200C`/`U+200D`）、单词连接符（`U+2060`）、正文夹杂 BOM（`U+FEFF`）、软连字符（`U+00AD`）及方向控制符（`U+200E`/`U+200F`），防范从网页/AI 对话框复制粘贴导致的隐性格式污染。
- **无缝接入 `rhythm-check` 与 `export-report --annotate-out`**：全部跨段边界漂移与零宽字符预警均已自动并入单页离线 HTML 答辩证据包及原生 Word `<w:comment>` 审阅批注副本。

## 本地 3 步开箱上手

```bash
# 1. 解压并安装依赖 & 跑全量自检（88/88）
unzip eng_deai_guard_R13.zip && cd eng_deai_guard_R13
pip install -r requirements.txt && PYTHONPATH=. pytest -v

# 2. 单独跑跨段合窗抗漂移 + 零宽字符体检（输出 JSON 指标）
PYTHONPATH=. python3 -m eng_deai_guard.cli rhythm-check --docx 毕业设计说明书初稿.docx

# 3. 一键全维体检：产出单页离线 HTML 答辩证据包 + 带原生 Word 批注的审阅副本
PYTHONPATH=. python3 -m eng_deai_guard.cli export-report \
  --docx 毕业设计说明书初稿.docx \
  --out 答辩证据包.html \
  --annotate-out 毕业设计_全维审阅批注版.docx \
  --expected-count 34
```

> 诚实边界声明：本地 Layer-1 节奏、压缩率、NCD 边界漂移与零宽字符体检不等同于知网/维普官方最终 AIGC 分数；大改终稿前仍应配合 `canary-sample` 与 `compare-canary` 在学校对应平台做 2,000–3,000 字小样本 A/B 实测。
