"""Clean-room GB/T 7714-2015/2025 citation-to-bibliography & textbook-ban auditor.

Clean-room architecture synthesized from:
- zxyasfas/gbt7714_check (MIT) & kkk431/citeguard-cn (Apache-2.0):
  1. Extracts in-text numeric citations ([1], [1-3], [4,5], superscript runs) and expands ranges.
  2. Locates the `参考文献` / `References` section and merges wrapped continuation paragraphs.
  3. Verifies 1-to-1 correspondence (dangling citations = ERROR, orphan refs = WARNING),
     sequential numbering 1..N, duplicate detection, and optional expected count (e.g. 34).
  4. Lints GB/T 7714-2015 vs 2025 type codes ([J]/[M]/[S]/[D]/[P]/[C]/[PP]) and enforces
     the undergraduate engineering thesis textbook-ban red line ([M] / 教材).
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Literal, Optional, Set, Tuple

from docx import Document

from .ooxml_guard import _para_text

StdVersion = Literal["2015", "2025"]

RE_REF_HEADING = re.compile(r"^\s*(?:参\s*考\s*文\s*献|references?)\s*[:：]?\s*$", re.IGNORECASE)
RE_END_OF_REFS = re.compile(r"^\s*(?:致\s*谢|附\s*录|攻读.*成果|声\s*明|acknowledgements?)\s*[:：]?\s*$", re.IGNORECASE)

RE_BODY_CIT_GROUP = re.compile(r"[\[\［]\s*(\d+(?:\s*[-–—~～,，、]\s*\d+)*)\s*[\]\］]")
RE_REF_ENTRY_START = re.compile(r"^\s*[\[\［]\s*(\d+)\s*[\]\］]\s*(.+)$")
RE_TYPE_MARKER = re.compile(r"\[([A-Z]{1,2})(?:/([A-Z]{2}))?\]")
RE_URL = re.compile(r"https?://\S+", re.IGNORECASE)
RE_LEADING_ZERO_ISSUE = re.compile(r"\(0\d+\)")
RE_CJK_CHAR = re.compile(r"[\u4e00-\u9fff]")
RE_TEXTBOOK_HINT = re.compile(r"(?:教科书|规划教材|本科教材|精品教材|高等院校.*教材)")

TYPE_CODES_2015: Set[str] = {"J", "M", "C", "D", "R", "S", "P", "N", "G", "A", "DB", "CP", "EB", "CM", "DS", "Z"}
TYPE_CODES_2025: Set[str] = TYPE_CODES_2015 | {"PP"}


def expand_citation_group(inner: str) -> Tuple[List[int], List[str]]:
    """Expand '1-3, 5' -> ([1, 2, 3, 5], errors), rejecting reversed or implausible ranges."""
    normalized = re.sub(r"[–—~～]", "-", inner)
    normalized = re.sub(r"[，、]", ",", normalized)
    ids: List[int] = []
    errors: List[str] = []

    for token in (t.strip() for t in normalized.split(",") if t.strip()):
        if "-" in token:
            parts = [p.strip() for p in token.split("-") if p.strip()]
            if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
                errors.append(f"引文区间格式异常: [{token}]")
                continue
            a, b = int(parts[0]), int(parts[1])
            if a > b:
                errors.append(f"引文区间倒序: [{a}-{b}]")
                continue
            if (b - a) > 50:
                errors.append(f"引文区间跨度异常 (>50): [{a}-{b}]")
                continue
            ids.extend(range(a, b + 1))
        elif token.isdigit():
            ids.append(int(token))
        else:
            errors.append(f"无法解析的引文编号: [{token}]")
    return ids, errors


def _parse_docx_body_and_refs(
    docx_path: str | Path,
) -> Tuple[List[Tuple[int, str]], List[Tuple[int, int, str]]]:
    """Split a .docx into body paragraphs and merged bibliography entries [(para_idx, ref_num, text)]."""
    doc = Document(str(docx_path))
    body_paras: List[Tuple[int, str]] = []
    ref_entries: List[Tuple[int, int, str]] = []

    in_refs = False
    for idx, para in enumerate(doc.paragraphs):
        txt = _para_text(para._p).strip()
        if not txt:
            continue
        if not in_refs and RE_REF_HEADING.match(txt):
            in_refs = True
            continue
        if in_refs and RE_END_OF_REFS.match(txt):
            in_refs = False
            continue

        if in_refs:
            m = RE_REF_ENTRY_START.match(txt)
            if m:
                ref_entries.append((idx, int(m.group(1)), m.group(2).strip()))
            elif ref_entries:
                # Merge wrapped continuation lines into the active reference entry
                prev_idx, prev_num, prev_txt = ref_entries[-1]
                ref_entries[-1] = (prev_idx, prev_num, f"{prev_txt} {txt}")
        else:
            body_paras.append((idx, txt))

    return body_paras, ref_entries


def audit_citations_docx(
    docx_path: str | Path,
    *,
    std: StdVersion = "2025",
    ban_textbooks: bool = True,
    expected_count: Optional[int] = None,
) -> Dict[str, Any]:
    """Audit in-text citations vs 参考文献 entries, GB/T 7714 type markers & textbook-ban rule."""
    body_paras, ref_entries = _parse_docx_body_and_refs(docx_path)
    valid_codes = TYPE_CODES_2025 if std == "2025" else TYPE_CODES_2015

    findings: List[Dict[str, Any]] = []
    cited_ids: Set[int] = set()
    first_appearance: List[int] = []
    seen_order: Set[int] = set()

    # 1. Parse in-text body citations
    for p_idx, txt in body_paras:
        for m in RE_BODY_CIT_GROUP.finditer(txt):
            expanded, errs = expand_citation_group(m.group(1))
            for err in errs:
                findings.append(
                    {
                        "severity": "ERROR",
                        "rule": "CITATION_RANGE_INVALID",
                        "location": f"body_para:{p_idx}",
                        "message": err,
                    }
                )
            for cid in expanded:
                cited_ids.add(cid)
                if cid not in seen_order:
                    seen_order.add(cid)
                    first_appearance.append(cid)

    # 2. Parse bibliography entries & lint GB/T 7714 + textbook ban
    ref_ids: List[int] = []
    ref_id_set: Set[int] = set()
    seen_titles: Set[str] = set()
    textbook_refs: List[int] = []

    if not ref_entries:
        findings.append(
            {
                "severity": "ERROR",
                "rule": "NO_BIBLIOGRAPHY_FOUND",
                "location": "document",
                "message": "未检测到「参考文献 / References」章节或编号条目。",
            }
        )

    for p_idx, num, content in ref_entries:
        ref_ids.append(num)
        if num in ref_id_set:
            findings.append(
                {
                    "severity": "ERROR",
                    "rule": "DUPLICATE_REF_NUMBER",
                    "location": f"ref:[{num}]",
                    "message": f"参考文献编号 [{num}] 重复出现。",
                }
            )
        ref_id_set.add(num)

        norm_key = re.sub(r"\s+", "", content.lower())[:60]
        if norm_key in seen_titles:
            findings.append(
                {
                    "severity": "WARNING",
                    "rule": "DUPLICATE_REF_CONTENT",
                    "location": f"ref:[{num}]",
                    "message": f"参考文献 [{num}] 内容疑似与前文条目重复。",
                }
            )
        seen_titles.add(norm_key)

        m_type = RE_TYPE_MARKER.search(content)
        if not m_type:
            findings.append(
                {
                    "severity": "WARNING",
                    "rule": "GBT7714_MISSING_TYPE_CODE",
                    "location": f"ref:[{num}]",
                    "message": f"参考文献 [{num}] 缺失 GB/T 7714 文献类型标识（如 [J]/[S]/[D]）。",
                }
            )
        else:
            code, carrier = m_type.group(1), m_type.group(2)
            if code not in valid_codes:
                findings.append(
                    {
                        "severity": "ERROR",
                        "rule": "GBT7714_INVALID_TYPE_CODE",
                        "location": f"ref:[{num}]",
                        "message": f"参考文献 [{num}] 使用了在 GB/T 7714—{std} 中无效的类型标识 [{code}]。",
                    }
                )
            if ban_textbooks and code == "M":
                textbook_refs.append(num)
                findings.append(
                    {
                        "severity": "ERROR",
                        "rule": "TEXTBOOK_BAN_VIOLATION",
                        "location": f"ref:[{num}]",
                        "message": f"参考文献 [{num}] 标记为专著/教材 [M]，触犯禁引教材红线，请核验并替换为期刊/标准文献。",
                    }
                )
            if RE_URL.search(content) and carrier != "OL":
                findings.append(
                    {
                        "severity": "WARNING",
                        "rule": "GBT7714_URL_MISSING_OL",
                        "location": f"ref:[{num}]",
                        "message": f"参考文献 [{num}] 含 URL 但文献标识未标注 /OL。",
                    }
                )

        if ban_textbooks and num not in textbook_refs and RE_TEXTBOOK_HINT.search(content):
            textbook_refs.append(num)
            findings.append(
                {
                    "severity": "ERROR",
                    "rule": "TEXTBOOK_BAN_VIOLATION",
                    "location": f"ref:[{num}]",
                    "message": f"参考文献 [{num}] 命中教材关键词，触犯禁引教材红线。",
                }
            )

        if RE_LEADING_ZERO_ISSUE.search(content):
            findings.append(
                {
                    "severity": "WARNING",
                    "rule": "GBT7714_LEADING_ZERO_ISSUE",
                    "location": f"ref:[{num}]",
                    "message": f"参考文献 [{num}] 期号含前导零（如 (04)），GB/T 7714 建议写作 (4)。",
                }
            )

        has_cjk = bool(RE_CJK_CHAR.search(content))
        if has_cjk and "et al" in content.lower():
            findings.append(
                {
                    "severity": "WARNING",
                    "rule": "GBT7714_ET_AL_MISMATCH",
                    "location": f"ref:[{num}]",
                    "message": f"中文参考文献 [{num}] 使用了 'et al.'，应统一为「等」。",
                }
            )

    # 3. 1-to-1 correspondence & sequential numbering checks
    dangling = sorted(cited_ids - ref_id_set)
    orphans = sorted(ref_id_set - cited_ids)
    expected_seq = list(range(1, len(ref_entries) + 1))

    if ref_entries and ref_ids != expected_seq:
        findings.append(
            {
                "severity": "ERROR",
                "rule": "REF_SEQUENCE_GAP_OR_ORDER",
                "location": "bibliography",
                "message": f"参考文献列表编号不连续或乱序（当前共 {len(ref_entries)} 条，编号为 {ref_ids[:10]}...）。",
            }
        )

    for cid in dangling:
        findings.append(
            {
                "severity": "ERROR",
                "rule": "DANGLING_CITATION",
                "location": f"citation:[{cid}]",
                "message": f"正文引用了 [{cid}]，但参考文献列表中无此条目。",
            }
        )

    for rid in orphans:
        findings.append(
            {
                "severity": "WARNING",
                "rule": "ORPHAN_REFERENCE",
                "location": f"ref:[{rid}]",
                "message": f"参考文献 [{rid}] 在正文中从未被引用（孤立文献）。",
            }
        )

    if expected_count is not None and len(ref_entries) != expected_count:
        findings.append(
            {
                "severity": "ERROR",
                "rule": "EXPECTED_REF_COUNT_MISMATCH",
                "location": "bibliography",
                "message": f"参考文献总数为 {len(ref_entries)} 条，与锁定基线 {expected_count} 条不一致。",
            }
        )

    error_count = sum(1 for f in findings if f["severity"] == "ERROR")
    warning_count = sum(1 for f in findings if f["severity"] == "WARNING")

    return {
        "docx": str(docx_path),
        "gbt7714_std": std,
        "bibliography_count": len(ref_entries),
        "body_cited_count": len(cited_ids),
        "dangling_citations": dangling,
        "orphan_references": orphans,
        "textbook_violations": sorted(set(textbook_refs)),
        "first_appearance_order": first_appearance,
        "error_count": error_count,
        "warning_count": warning_count,
        "passed": error_count == 0,
        "findings": findings,
    }
