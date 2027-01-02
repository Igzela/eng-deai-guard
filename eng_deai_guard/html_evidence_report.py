"""Single-file self-contained static HTML Defense Evidence & Full-Thesis Audit Report exporter.

Clean-room synthesis of permissive MIT / Apache-2.0 open-source engineering patterns:
- Pure-CSS light/dark/@media print responsive layout, @page A4 print margins, and
  zero-JS collapsible context via native <details>/<summary> (inspired by jaseg/wsdiff, MIT).
- Enforced zero-network invariant (zero external URLs, zero fetch/XHR/importScripts),
  SHA-256 input file fingerprints, deterministic SOURCE_DATE_EPOCH support, and explicit
  "Verification Scope / Threat Model" footer (inspired by moonrunnerkc/gemma-witness, MIT).
- Strict html.escape(..., quote=True) on every dynamic field to prevent HTML/XSS injection
  (lesson from RI-SE/dataprov v3.3.0 Oct 2026 fix, MIT).
- Deterministic health score formula + honest PASS / FAIL / WARN / NOT_MEASURED badges
  so unmeasured Layer-2 official CNKI/CQVIP scores are never conflated with zero risk
  (inspired by kim40404/qa-anything, MIT & ProofAgent-ai/proofagent-harness, Apache-2.0).

Zero new third-party dependencies (pure Python stdlib + existing python-docx).
"""

from __future__ import annotations

from datetime import datetime, timezone
import difflib
import html
import json
import os
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional, Sequence, Tuple

from docx import Document

from .bilingual_audit import (
    audit_bilingual_pair,
    extract_abstracts_from_docx,
    lint_en_abstract,
    load_glossary,
)
from .citation_audit import audit_citations_docx
from .crossref_audit import audit_crossrefs_docx
from .ooxml_comments import attach_docx_comments
from .ooxml_guard import inspect_docx
from .provenance import sha256_file, verify_chain
from .rhythm_profiler import profile_cross_paragraph_windows
from .table_prose_audit import audit_table_prose_consistency


def _esc(val: Any) -> str:
    """Strict HTML escaping for all dynamic strings and attribute values."""
    return html.escape("" if val is None else str(val), quote=True)


def _utc_timestamp() -> str:
    """Respect SOURCE_DATE_EPOCH for reproducible evidence builds."""
    epoch_env = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch_env and epoch_env.isdigit():
        dt = datetime.fromtimestamp(int(epoch_env), tz=timezone.utc)
    else:
        dt = datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def compute_health_score(
    *,
    error_count: int,
    warning_count: int,
) -> int:
    """Deterministic health score: max(0, 100 - 15*errors - 3*warnings)."""
    return max(0, 100 - (15 * max(0, error_count) + 3 * max(0, warning_count)))


def _inline_char_diff(old: str, new: str) -> Tuple[str, str]:
    """Render HTML-escaped intraline character diff for before/after prose pairs."""
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    left_parts: List[str] = []
    right_parts: List[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        l_seg = _esc(old[i1:i2])
        r_seg = _esc(new[j1:j2])
        if tag == "equal":
            left_parts.append(l_seg)
            right_parts.append(r_seg)
        elif tag == "delete":
            left_parts.append(f"<del>{l_seg}</del>")
        elif tag == "insert":
            right_parts.append(f"<ins>{r_seg}</ins>")
        elif tag == "replace":
            left_parts.append(f"<del>{l_seg}</del>")
            right_parts.append(f"<ins>{r_seg}</ins>")
    return "".join(left_parts), "".join(right_parts)


def build_paragraph_diff_rows(
    before_docx: str | Path,
    after_docx: str | Path,
) -> Dict[str, Any]:
    """Compute paragraph-aligned side-by-side prose diffs between before and after .docx."""
    before_paras = [p.text.strip() for p in Document(str(before_docx)).paragraphs if p.text.strip()]
    after_paras = [p.text.strip() for p in Document(str(after_docx)).paragraphs if p.text.strip()]

    sm = difflib.SequenceMatcher(None, before_paras, after_paras, autojunk=False)
    changed_rows: List[Dict[str, Any]] = []
    unchanged_count = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            unchanged_count += i2 - i1
        elif tag == "replace":
            max_len = max(i2 - i1, j2 - j1)
            for k in range(max_len):
                old_t = before_paras[i1 + k] if (i1 + k) < i2 else ""
                new_t = after_paras[j1 + k] if (j1 + k) < j2 else ""
                l_html, r_html = _inline_char_diff(old_t, new_t)
                changed_rows.append({
                    "kind": "MODIFIED" if (old_t and new_t) else ("DELETED" if old_t else "ADDED"),
                    "before_idx": (i1 + k) if old_t else None,
                    "after_idx": (j1 + k) if new_t else None,
                    "left_html": l_html,
                    "right_html": r_html,
                })
        elif tag == "delete":
            for idx in range(i1, i2):
                changed_rows.append({
                    "kind": "DELETED",
                    "before_idx": idx,
                    "after_idx": None,
                    "left_html": f"<del>{_esc(before_paras[idx])}</del>",
                    "right_html": "",
                })
        elif tag == "insert":
            for idx in range(j1, j2):
                changed_rows.append({
                    "kind": "ADDED",
                    "before_idx": None,
                    "after_idx": idx,
                    "left_html": "",
                    "right_html": f"<ins>{_esc(after_paras[idx])}</ins>",
                })

    return {
        "before_count": len(before_paras),
        "after_count": len(after_paras),
        "unchanged_count": unchanged_count,
        "changed_count": len(changed_rows),
        "rows": changed_rows,
    }


def collect_full_audit_bundle(
    docx_path: str | Path,
    *,
    before_docx: Optional[str | Path] = None,
    audit_log: Optional[str | Path] = None,
    canary_json: Optional[str | Path] = None,
    glossary_path: Optional[str | Path] = None,
    expected_ref_count: Optional[int] = None,
    gbt7714_std: str = "2025",
    ban_textbooks: bool = True,
    strict_glossary: bool = False,
) -> Dict[str, Any]:
    """Run all Layer-1 engineering audits on a thesis .docx and collect optional evidence."""
    docx_p = Path(docx_path)
    doc = Document(str(docx_p))
    paras = [p.text for p in doc.paragraphs]

    # Core Layer-1 audits
    ooxml_res = inspect_docx(docx_p)
    rhythm_res = profile_cross_paragraph_windows(paras)
    tables_res = audit_table_prose_consistency(docx_p)
    citations_res = audit_citations_docx(
        docx_p,
        std=gbt7714_std,
        ban_textbooks=ban_textbooks,
        expected_count=expected_ref_count,
    )
    crossrefs_res = audit_crossrefs_docx(docx_p)

    zh_abs, en_abs = extract_abstracts_from_docx(docx_p)
    if zh_abs.strip() and en_abs.strip():
        glossary = load_glossary(glossary_path)
        bilingual_res: Dict[str, Any] = audit_bilingual_pair(
            zh_abs, en_abs, glossary=glossary, strict_glossary=strict_glossary
        )
        bilingual_status = "PASS" if bilingual_res["passed"] else "FAIL"
    else:
        bilingual_res = {
            "passed": True,
            "summary": {"error_count": 0, "warning_count": 0},
            "errors": [],
            "warnings": [],
            "note": "No paired '摘要' / 'Abstract' section detected in .docx.",
        }
        bilingual_status = "NOT_MEASURED"

    if en_abs.strip():
        en_lint_res: Dict[str, Any] = lint_en_abstract(en_abs)
        if en_lint_res["status"] == "ABSTAIN_TOO_SHORT":
            en_lint_status = "NOT_MEASURED"
        else:
            en_lint_status = "PASS" if en_lint_res["passed"] else "WARN"
    else:
        en_lint_res = {
            "status": "NOT_MEASURED",
            "passed": True,
            "word_count": 0,
            "slop_score": 0.0,
            "findings": [],
        }
        en_lint_status = "NOT_MEASURED"

    # Optional SHA-256 provenance ledger verification
    if audit_log:
        audit_p = Path(audit_log)
        prov_res = verify_chain(audit_p)
        prov_status = "PASS" if prov_res.get("intact") else "FAIL"
    else:
        prov_res = {"intact": None, "note": "No JSONL provenance ledger supplied."}
        prov_status = "NOT_MEASURED"

    # Optional Layer-2 official Canary A/B report JSON
    if canary_json:
        canary_p = Path(canary_json)
        canary_res = json.loads(canary_p.read_text(encoding="utf-8"))
        canary_status = "MEASURED"
    else:
        canary_res = None
        canary_status = "NOT_MEASURED"

    # Optional Before vs After side-by-side prose diff
    diff_res = build_paragraph_diff_rows(before_docx, docx_p) if before_docx else None

    # Input artifact SHA-256 manifest
    artifacts: List[Dict[str, Any]] = [
        {
            "role": "Target Thesis (.docx)",
            "name": docx_p.name,
            "bytes": docx_p.stat().st_size,
            "sha256": sha256_file(docx_p),
        }
    ]
    if before_docx:
        bp = Path(before_docx)
        artifacts.append({
            "role": "Baseline Before (.docx)",
            "name": bp.name,
            "bytes": bp.stat().st_size,
            "sha256": sha256_file(bp),
        })
    if audit_log:
        ap = Path(audit_log)
        artifacts.append({
            "role": "SHA-256 Provenance Ledger (.jsonl)",
            "name": ap.name,
            "bytes": ap.stat().st_size,
            "sha256": sha256_file(ap),
        })
    if canary_json:
        cp = Path(canary_json)
        artifacts.append({
            "role": "Layer-2 Official Canary Comparison (.json)",
            "name": cp.name,
            "bytes": cp.stat().st_size,
            "sha256": sha256_file(cp),
        })

    # Aggregate error & warning counts across all hard Layer-1 gates
    total_errors = (
        tables_res.get("conflict_count", 0)
        + citations_res.get("error_count", 0)
        + crossrefs_res.get("error_count", 0)
        + bilingual_res.get("summary", {}).get("error_count", 0)
        + (0 if prov_status != "FAIL" else 1)
    )
    total_warnings = (
        rhythm_res.get("flagged_window_count", 0)
        + len(rhythm_res.get("boundary_drifts", []))
        + len(rhythm_res.get("opening_collisions", []))
        + len(rhythm_res.get("invisible_char_alerts", []))
        + citations_res.get("warning_count", 0)
        + crossrefs_res.get("warning_count", 0)
        + bilingual_res.get("summary", {}).get("warning_count", 0)
        + (1 if en_lint_status == "WARN" else 0)
    )
    health_score = compute_health_score(error_count=total_errors, warning_count=total_warnings)

    return {
        "generated_at": _utc_timestamp(),
        "thesis_filename": docx_p.name,
        "health_score": health_score,
        "passed": total_errors == 0,
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "artifacts": artifacts,
        "statuses": {
            "ooxml_guard": "PASS",
            "table_prose": "PASS" if tables_res["passed"] else "FAIL",
            "citations": "PASS" if citations_res["passed"] else "FAIL",
            "crossrefs": "PASS" if crossrefs_res["passed"] else "FAIL",
            "bilingual": bilingual_status,
            "en_abstract_lint": en_lint_status,
            "rhythm": "PASS" if (rhythm_res["flagged_window_count"] == 0 and not rhythm_res.get("boundary_drifts") and not rhythm_res.get("invisible_char_alerts")) else "WARN",
            "provenance_chain": prov_status,
            "layer2_official_canary": canary_status,
        },
        "ooxml": ooxml_res,
        "rhythm": rhythm_res,
        "tables": tables_res,
        "citations": citations_res,
        "crossrefs": crossrefs_res,
        "bilingual": bilingual_res,
        "en_lint": en_lint_res,
        "provenance": prov_res,
        "canary": canary_res,
        "diff": diff_res,
    }


def _badge(status: str) -> str:
    cls_map = {
        "PASS": "badge-pass",
        "MEASURED": "badge-pass",
        "FAIL": "badge-fail",
        "WARN": "badge-warn",
        "NOT_MEASURED": "badge-muted",
    }
    cls = cls_map.get(status, "badge-muted")
    return f'<span class="badge {cls}">{_esc(status)}</span>'


def render_html_evidence_report(bundle: Dict[str, Any]) -> str:
    """Render a zero-JS, zero-network, A4-printable static HTML evidence report."""
    st = bundle["statuses"]
    ooxml = bundle["ooxml"]
    tables = bundle["tables"]
    cits = bundle["citations"]
    xrefs = bundle.get("crossrefs", {"passed": True, "error_count": 0, "warning_count": 0, "summary": {}, "findings": []})
    bi = bundle["bilingual"]
    en_l = bundle["en_lint"]
    rhy = bundle["rhythm"]
    prov = bundle["provenance"]
    canary = bundle["canary"]
    diff = bundle["diff"]

    overall_badge = _badge("PASS" if bundle["passed"] else "FAIL")

    # 1. Summary matrix rows
    summary_rows = [
        (
            "OOXML 公式与域代码安全盘点",
            "Layer 1",
            st["ooxml_guard"],
            f"总段落 {ooxml['total_paragraphs']} | 纯正文可安全改写 {ooxml['safe_prose_count']} | "
            f"公式/域代码/上下标硬保护 {ooxml['protected_count']}",
        ),
        (
            "表文数值与物理单位一致性 (<w:tbl>)",
            "Layer 1",
            st["table_prose"],
            f"解析表格 {tables['table_count']} 个 | 核验一致 {tables['verified_matches_count']} 项 | "
            f"表文冲突 {tables['conflict_count']} 项",
        ),
        (
            f"GB/T 7714-{cits['gbt7714_std']} 引文与禁引教材 [M] 门禁",
            "Layer 1",
            st["citations"],
            f"文献条目 {cits['bibliography_count']} 篇 | 文内实引 {cits['body_cited_count']} 篇 | "
            f"硬错误 {cits['error_count']} | 警告 {cits['warning_count']}",
        ),
        (
            "图/表/公式编号连续性、SEQ/REF 断链与近重复句",
            "Layer 1",
            st.get("crossrefs", "PASS"),
            f"图 {xrefs.get('summary', {}).get('figures_defined', 0)} / 表 {xrefs.get('summary', {}).get('tables_defined', 0)} / "
            f"式 {xrefs.get('summary', {}).get('equations_defined', 0)} | "
            f"硬错误 {xrefs.get('error_count', 0)} | 警告 {xrefs.get('warning_count', 0)}",
        ),
        (
            "中英双语数值/国标号与术语锁",
            "Layer 1",
            st["bilingual"],
            f"硬错误 {bi['summary'].get('error_count', 0)} | 警告 {bi['summary'].get('warning_count', 0)}"
            if st["bilingual"] != "NOT_MEASURED"
            else _esc(bi.get("note", "未检测到成对中英文摘要")),
        ),
        (
            "英文摘要结构化去 AI 风格初筛",
            "Layer 1",
            st["en_abstract_lint"],
            f"词数 {en_l.get('word_count', 0)} | Slop 分 {en_l.get('slop_score', 0.0)} / 门禁 {en_l.get('gate_score', 25.0)}"
            if st["en_abstract_lint"] != "NOT_MEASURED"
            else f"词数 {en_l.get('word_count', 0)}（<100 词自动弃权防误报）",
        ),
        (
            "跨段 300–550 字节奏指纹 (CV / MATTR)",
            "Layer 1",
            st["rhythm"],
            f"滑窗 {rhy['window_count']} 个 | 预警窗口 {rhy['flagged_window_count']} 个 | "
            f"三段同前缀 {len(rhy['opening_collisions'])} 处",
        ),
        (
            "SHA-256 哈希链写作/改写存证账本",
            "Evidence",
            st["provenance_chain"],
            f"链完整性: {'INTACT' if prov.get('intact') else 'BROKEN'}"
            if st["provenance_chain"] != "NOT_MEASURED"
            else "未挂载 .jsonl 存证账本（可通过 --audit-log 注入）",
        ),
        (
            "知网/维普 2,000–3,000 字 A/B Canary 官方实测",
            "Layer 2 (真值)",
            st["layer2_official_canary"],
            f"官方转黑率: {canary.get('turn_black_rate', 'N/A')} | 标红字数变化: {canary.get('flagged_char_delta', 'N/A')}"
            if canary is not None
            else "尚未注入官方平台 A/B 探针 JSON（本地 Layer 1 不等同于官方分数）",
        ),
    ]

    summary_html = "\n".join(
        f"<tr><td>{_esc(name)}</td><td>{_esc(layer)}</td><td>{_badge(status)}</td><td>{_esc(detail)}</td></tr>"
        for name, layer, status, detail in summary_rows
    )

    # 2. Findings sections
    findings_blocks: List[str] = []

    if tables["conflicts"]:
        items = "".join(
            f"<li><strong>{_esc(c.get('type', 'CONFLICT'))}</strong>: {_esc(c.get('message', c))}</li>"
            for c in tables["conflicts"]
        )
        findings_blocks.append(
            f"<details open><summary>表文数值/单位冲突 ({len(tables['conflicts'])})</summary><ul>{items}</ul></details>"
        )

    if cits["findings"]:
        items = "".join(
            f"<li>[{_esc(f.get('severity', 'INFO'))}] <strong>{_esc(f.get('code', ''))}</strong>: {_esc(f.get('message', ''))}</li>"
            for f in cits["findings"]
        )
        findings_blocks.append(
            f"<details open><summary>GB/T 7714 引文与参考文献核验明细 ({len(cits['findings'])})</summary><ul>{items}</ul></details>"
        )

    if xrefs.get("findings"):
        items = "".join(
            f"<li>[{_esc(f.get('severity', 'INFO'))}] <strong>{_esc(f.get('code', ''))}</strong>: {_esc(f.get('message', ''))}</li>"
            for f in xrefs["findings"]
        )
        findings_blocks.append(
            f"<details open><summary>图/表/公式交叉引用与内部重复句明细 ({len(xrefs['findings'])})</summary><ul>{items}</ul></details>"
        )

    bi_issues = list(bi.get("errors", [])) + list(bi.get("warnings", []))
    if bi_issues:
        items = "".join(
            f"<li>[{_esc(x.get('severity', 'WARN'))}] <strong>{_esc(x.get('code', ''))}</strong>: {_esc(x.get('message', ''))}</li>"
            for x in bi_issues
        )
        findings_blocks.append(
            f"<details open><summary>双语数值/术语锁问题明细 ({len(bi_issues)})</summary><ul>{items}</ul></details>"
        )

    if en_l.get("findings"):
        items = "".join(
            f"<li><strong>{_esc(x.get('code', ''))}</strong> (<code>{_esc(x.get('match', ''))}</code>): {_esc(x.get('description', ''))}</li>"
            for x in en_l["findings"]
        )
        findings_blocks.append(
            f"<details><summary>英文摘要结构化去 AI 提示 ({len(en_l['findings'])})</summary><ul>{items}</ul></details>"
        )

    if rhy.get("flagged_windows") or rhy.get("opening_collisions"):
        items = "".join(
            f"<li>滑窗 #{_esc(w.get('window_index'))}: CV={_esc(w.get('sentence_length_cv'))}, "
            f"MATTR={_esc(w.get('mattr'))} — {_esc(w.get('reason', 'rhythmic uniformity'))}</li>"
            for w in rhy.get("flagged_windows", [])
        )
        for col in rhy.get("opening_collisions", []):
            items += f"<li>连续三段同前缀: {_esc(col)}</li>"
        findings_blocks.append(
            f"<details><summary>跨段节奏指纹预警 ({rhy['flagged_window_count'] + len(rhy['opening_collisions'])})</summary><ul>{items}</ul></details>"
        )

    if not findings_blocks:
        findings_blocks.append('<p class="clean-note">全部已启用 Layer 1 门禁零冲突、零警告通过。</p>')

    # 3. Side-by-side prose diff section
    if diff is not None:
        if diff["rows"]:
            diff_trs = "\n".join(
                f"<tr>"
                f"<td class=\"diff-meta\">{_esc(r['kind'])}<br>B:{_esc(r['before_idx'])} / A:{_esc(r['after_idx'])}</td>"
                f"<td class=\"diff-cell\">{r['left_html']}</td>"
                f"<td class=\"diff-cell\">{r['right_html']}</td>"
                f"</tr>"
                for r in diff["rows"]
            )
            diff_section = (
                f"<section><h2>3. 改写前后正文对照 Diff（共变动 {diff['changed_count']} 段，折叠未变动 {diff['unchanged_count']} 段）</h2>"
                f"<details open><summary>展开/折叠逐段字符级差异表</summary>"
                f"<table class=\"diff-table\"><thead><tr><th>变更</th><th>改写前 (Before)</th><th>改写后 (After)</th></tr></thead>"
                f"<tbody>{diff_trs}</tbody></table></details></section>"
            )
        else:
            diff_section = (
                f"<section><h2>3. 改写前后正文对照 Diff</h2>"
                f"<p class=\"clean-note\">Before 与 After 文档正文段落完全一致（{diff['unchanged_count']} 段无差异）。</p></section>"
            )
    else:
        diff_section = (
            "<section><h2>3. 改写前后正文对照 Diff</h2>"
            "<p class=\"muted-note\">未传入 --before-docx，跳过改写前后差异对照。</p></section>"
        )

    # 4. SHA-256 Artifact Fingerprint Table
    art_rows = "\n".join(
        f"<tr><td>{_esc(a['role'])}</td><td><code>{_esc(a['name'])}</code></td>"
        f"<td>{_esc(a['bytes'])} B</td><td class=\"mono\">{_esc(a['sha256'])}</td></tr>"
        for a in bundle["artifacts"]
    )

    css = """
:root {
  --bg: #ffffff;
  --fg: #18181b;
  --muted: #52525b;
  --card: #f8fafc;
  --border: #d4d4d8;
  --pass-bg: #dcfce7;
  --pass-fg: #166534;
  --fail-bg: #fee2e2;
  --fail-fg: #991b1b;
  --warn-bg: #fef3c7;
  --warn-fg: #92400e;
  --muted-bg: #e4e4e7;
  --muted-fg: #3f3f46;
  --del-bg: #fecaca;
  --ins-bg: #bbf7d0;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f172a;
    --fg: #f1f5f9;
    --muted: #94a3b8;
    --card: #1e293b;
    --border: #334155;
    --pass-bg: #14532d;
    --pass-fg: #bbf7d0;
    --fail-bg: #7f1d1d;
    --fail-fg: #fecaca;
    --warn-bg: #78350f;
    --warn-fg: #fde68a;
    --muted-bg: #334155;
    --muted-fg: #cbd5e1;
    --del-bg: #7f1d1d;
    --ins-bg: #14532d;
  }
}
@page { size: A4; margin: 14mm; }
@media print {
  :root {
    --bg: #ffffff; --fg: #000000; --muted: #333333;
    --card: #ffffff; --border: #666666;
    --del-bg: #ffd6d6; --ins-bg: #d6ffd6;
  }
  body { font-size: 10pt; }
  details { display: block; }
  section, tr, details { break-inside: avoid; }
}
* { box-sizing: border-box; }
body {
  margin: 0; padding: 24px; background: var(--bg); color: var(--fg);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  line-height: 1.55; max-width: 1120px; margin-inline: auto;
}
header { border-bottom: 2px solid var(--border); padding-bottom: 14px; margin-bottom: 20px; }
h1 { margin: 0 0 8px 0; font-size: 1.5rem; }
h2 { font-size: 1.15rem; margin: 24px 0 10px 0; border-left: 4px solid var(--fg); padding-left: 10px; }
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 16px 0; }
.kpi { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; }
.kpi-label { font-size: 0.82rem; color: var(--muted); }
.kpi-val { font-size: 1.35rem; font-weight: 700; margin-top: 4px; }
table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 0.9rem; }
th, td { border: 1px solid var(--border); padding: 8px 10px; text-align: left; vertical-align: top; }
th { background: var(--card); font-weight: 600; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.78rem; font-weight: 700; border: 1px solid currentColor; }
.badge-pass { background: var(--pass-bg); color: var(--pass-fg); }
.badge-fail { background: var(--fail-bg); color: var(--fail-fg); }
.badge-warn { background: var(--warn-bg); color: var(--warn-fg); }
.badge-muted { background: var(--muted-bg); color: var(--muted-fg); }
details { background: var(--card); border: 1px solid var(--border); border-radius: 6px; padding: 10px 14px; margin: 10px 0; }
summary { cursor: pointer; font-weight: 600; }
.diff-table td.diff-meta { width: 12%; font-size: 0.78rem; color: var(--muted); white-space: nowrap; }
.diff-table td.diff-cell { width: 44%; word-break: break-word; }
del { background: var(--del-bg); text-decoration: line-through; padding: 0 2px; }
ins { background: var(--ins-bg); text-decoration: none; padding: 0 2px; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.78rem; word-break: break-all; }
.clean-note { color: var(--pass-fg); font-weight: 600; }
.muted-note { color: var(--muted); }
footer { margin-top: 28px; padding-top: 12px; border-top: 1px solid var(--border); font-size: 0.82rem; color: var(--muted); }
"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>工科毕设审阅与答辩证据报告 — {_esc(bundle['thesis_filename'])}</title>
<style>{css}</style>
</head>
<body>
<header>
  <h1>工科毕设零损耗审阅与答辩证据包 {overall_badge}</h1>
  <div>目标文档：<code>{_esc(bundle['thesis_filename'])}</code> &nbsp;|&nbsp; 生成时间：{_esc(bundle['generated_at'])}</div>
</header>

<div class="kpi-grid">
  <div class="kpi"><div class="kpi-label">综合健康分 (Layer 1)</div><div class="kpi-val">{bundle['health_score']} / 100</div></div>
  <div class="kpi"><div class="kpi-label">硬错误 (Errors)</div><div class="kpi-val">{bundle['total_errors']}</div></div>
  <div class="kpi"><div class="kpi-label">预警项 (Warnings)</div><div class="kpi-val">{bundle['total_warnings']}</div></div>
  <div class="kpi"><div class="kpi-label">公式/域代码保护段</div><div class="kpi-val">{ooxml['protected_count']}</div></div>
</div>

<section>
  <h2>1. 全维工科门禁总览（严格区分 Layer 1 本地护栏与 Layer 2 官方真值）</h2>
  <table>
    <thead><tr><th>核验维度</th><th>层级</th><th>状态</th><th>实测摘要</th></tr></thead>
    <tbody>{summary_html}</tbody>
  </table>
</section>

<section>
  <h2>2. 问题明细与可复核证据</h2>
  {"".join(findings_blocks)}
</section>

{diff_section}

<section>
  <h2>4. 输入文件 SHA-256 指纹与防篡改存证清单</h2>
  <table>
    <thead><tr><th>资产角色</th><th>文件名</th><th>大小</th><th>SHA-256 摘要</th></tr></thead>
    <tbody>{art_rows}</tbody>
  </table>
</section>

<footer>
  <strong>Verification Scope &amp; Honesty Notice（核验边界声明）</strong>：本 HTML 报告为纯离线单文件生成（零外部网络请求、零 JavaScript 依赖），
  用于证明改写前后工程数值、物理单位、国标号、OMML 公式/域代码、表文一致性与 GB/T 7714 引文链的完整性，并固化输入文件 SHA-256 指纹与哈希链日志。
  Layer 1 本地检查结果不等同于知网（CNKI）或维普（CQVIP）官方 AIGC 检测真值；如未注入 Layer 2 官方 2,000–3,000 字 A/B Canary 实测数据，对应栏明确标为 NOT_MEASURED。
</footer>
</body>
</html>
"""


def build_audit_comments_map(bundle: Dict[str, Any]) -> Dict[int, List[str]]:
    """Convert paragraph-anchored Layer-1 audit findings into a non-destructive Word comment map."""
    comments: Dict[int, List[str]] = {}

    def _add(idx: int, msg: str) -> None:
        comments.setdefault(max(0, int(idx)), []).append(msg)

    for c in bundle.get("tables", {}).get("conflicts", []):
        p_idx = c.get("paragraph_index", 0)
        _add(p_idx, f"[表文一致冲突/{c.get('type', 'CONFLICT')}] {c.get('message', c)}")

    for f in bundle.get("citations", {}).get("findings", []):
        p_idx = f.get("paragraph_index", 0)
        _add(p_idx, f"[引文核验/{f.get('severity', 'INFO')}/{f.get('code', '')}] {f.get('message', '')}")

    for f in bundle.get("crossrefs", {}).get("findings", []):
        p_idx = f.get("paragraph_index", f.get("paragraph_a", 0))
        _add(p_idx, f"[交叉引用/{f.get('severity', 'INFO')}/{f.get('code', '')}] {f.get('message', '')}")

    rhy = bundle.get("rhythm", {})
    for inv_a in rhy.get("invisible_char_alerts", []):
        _add(inv_a.get("paragraph_index", 0), f"[隐藏不可见字符/INVISIBLE_CHAR] {inv_a.get('message', '')}")
    for bd in rhy.get("boundary_drifts", []):
        r_paras = bd.get("right_paragraphs") or [0]
        _add(r_paras[0], f"[跨段边界漂移/BOUNDARY_DRIFT] {'；'.join(bd.get('reasons', []))}")
    for w in rhy.get("flagged_windows", []):
        idxs = w.get("paragraph_indices") or [0]
        flags_str = "；".join(w.get("flags", []))
        _add(idxs[0], f"[节奏指纹预警] {flags_str}")
    for col in rhy.get("opening_collisions", []):
        idxs = col.get("paragraph_indices") or [0]
        _add(idxs[0], f"[连续段落同开头] 连续 {col.get('count')} 段以 '{col.get('shared_prefix')}' 开头，建议打破模板句首。")

    return comments


def export_html_evidence_report(
    docx_path: str | Path,
    out_html: str | Path,
    *,
    before_docx: Optional[str | Path] = None,
    audit_log: Optional[str | Path] = None,
    canary_json: Optional[str | Path] = None,
    glossary_path: Optional[str | Path] = None,
    expected_ref_count: Optional[int] = None,
    gbt7714_std: str = "2025",
    ban_textbooks: bool = True,
    strict_glossary: bool = False,
    annotate_out: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Run full thesis audit, write static HTML report, and optionally export Word-commented review .docx."""
    bundle = collect_full_audit_bundle(
        docx_path,
        before_docx=before_docx,
        audit_log=audit_log,
        canary_json=canary_json,
        glossary_path=glossary_path,
        expected_ref_count=expected_ref_count,
        gbt7714_std=gbt7714_std,
        ban_textbooks=ban_textbooks,
        strict_glossary=strict_glossary,
    )
    html_str = render_html_evidence_report(bundle)
    out_p = Path(out_html)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(html_str, encoding="utf-8")

    annotate_summary = None
    if annotate_out is not None:
        comments_map = build_audit_comments_map(bundle)
        if comments_map:
            annotate_summary = attach_docx_comments(
                docx_path,
                annotate_out,
                comments_map,
                author="eng_deai_guard",
                initials="EDG",
            )
        else:
            ann_p = Path(annotate_out)
            ann_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(docx_path), str(ann_p))
            annotate_summary = {
                "src": str(docx_path),
                "out": str(ann_p),
                "attached_count": 0,
                "xml_invariance_verified": True,
                "attached": [],
            }

    return {
        "out_html": str(out_p),
        "bytes": out_p.stat().st_size,
        "html_sha256": sha256_file(out_p),
        "passed": bundle["passed"],
        "health_score": bundle["health_score"],
        "total_errors": bundle["total_errors"],
        "total_warnings": bundle["total_warnings"],
        "statuses": bundle["statuses"],
        "annotate_summary": annotate_summary,
    }
