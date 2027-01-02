"""Clean-room Word .docx Figure/Table/Equation caption numbering, cross-reference integrity,
Word SEQ/REF field error detection, and internal near-duplicate sentence auditor (R08).

Clean-room synthesis of permissive MIT / Apache-2.0 open-source engineering patterns:
- Word OOXML SEQ/REF/STYLEREF field inspection & broken cross-reference error string
  detection ('Error! Reference source not found' / '错误!未找到引用源') inspired by
  ndl303/sphinx2word (MIT), yfyang86/tex2word (MIT), and CasualOffice/opendoc (Apache-2.0).
- Figure/table/equation numbering continuity & forward/dangling cross-ref auditing
  inspired by cdz-111/docx-skills (MIT) and alexjungaalto/mlthesis (MIT).
- Multi-stage internal near-duplicate sentence detection (exact normalized SHA-256 +
  4-char CJK/word shingling Jaccard >= 0.80) inspired by seomoz/simhash-py (MIT) and
  HoneyMeta/ai-check-skills (MIT, internalRepetition).

Zero new third-party dependencies (pure Python stdlib + existing python-docx/lxml).
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
from pathlib import Path
import re
from typing import Any, Dict, List, Sequence, Set, Tuple

from docx import Document

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Word / LibreOffice broken cross-reference error strings
BROKEN_REF_ERROR_RE = re.compile(
    r"(?:Error!\s*Reference\s+source\s+not\s+found\.?"
    r"|错误[!！]\s*未找到引用源[。.]?"
    r"|錯誤[:：]\s*找不到參照來源[。.]?"
    r"|Error!\s*Bookmark\s+not\s+defined\.?"
    r"|错误[!！]\s*未定义书签[。.]?)",
    re.IGNORECASE,
)

# Caption definitions at paragraph start: 图 1-1 / 图1.1 / 表 2-3 / 表2-3
FIG_CAPTION_RE = re.compile(r"^\s*图\s*(\d+[-—–.]\d+|\d+)\b")
TBL_CAPTION_RE = re.compile(r"^\s*表\s*(\d+[-—–.]\d+|\d+)\b")

# Equation numbers typically at end of equation paragraph: (3-1), （3-1）, (3.1)
EQ_DEF_RE = re.compile(r"[（(]\s*(\d+[-—–.]\d+)\s*[)）]\s*$")

# In-text cross-references: 如图1-1 / 见图 2-3 / 如表2-1 / 由式(3-1) / 式（3-2）
FIG_REF_RE = re.compile(r"(?:如|见|由|在)?\s*图\s*(\d+[-—–.]\d+|\d+)")
TBL_REF_RE = re.compile(r"(?:如|见|由|在)?\s*表\s*(\d+[-—–.]\d+|\d+)")
EQ_REF_RE = re.compile(r"(?:公式|式)\s*[（(]\s*(\d+[-—–.]\d+)\s*[)）]")

# Word OOXML field instructions: SEQ Figure / SEQ Table / REF _Ref123 / STYLEREF 1
FIELD_INSTR_RE = re.compile(r"\b(SEQ|REF|STYLEREF|PAGEREF)\s+([^\s\\]+)", re.IGNORECASE)

# Sentence splitter for internal near-duplicate detection
SENT_SPLIT_RE = re.compile(r"(?<=[。！？!?])\s*|\n+")
NORM_STRIP_RE = re.compile(r"[\s，,。\.；;：:、（）()\[\]“”\"'—–\-]+")


def _norm_label(raw: str) -> str:
    """Normalize chapter-item label separators ('3—1', '3.1' -> '3-1')."""
    return re.sub(r"[—–.]", "-", raw.strip())


def _parse_label_tuple(label: str) -> Tuple[int, ...]:
    parts = [int(x) for x in re.findall(r"\d+", label)]
    return tuple(parts)


def _check_sequence_continuity(
    kind: str,
    defined_labels: List[Tuple[int, str]],
) -> List[Dict[str, Any]]:
    """Verify no duplicate captions and sequential numbering within each chapter."""
    findings: List[Dict[str, Any]] = []
    seen: Dict[str, int] = {}
    by_chapter: Dict[int, List[Tuple[int, int, str]]] = defaultdict(list)

    for para_idx, label in defined_labels:
        if label in seen:
            findings.append({
                "severity": "ERROR",
                "code": f"DUPLICATE_{kind}_CAPTION",
                "label": label,
                "paragraph_index": para_idx,
                "first_seen_paragraph": seen[label],
                "message": f"Duplicate {kind} caption '{label}' at paragraph {para_idx} (already defined at {seen[label]}).",
            })
        else:
            seen[label] = para_idx

        tup = _parse_label_tuple(label)
        if len(tup) == 2:
            by_chapter[tup[0]].append((tup[1], para_idx, label))
        elif len(tup) == 1:
            by_chapter[0].append((tup[0], para_idx, label))

    for chap, entries in sorted(by_chapter.items()):
        nums = [e[0] for e in entries]
        expected = 1
        for num, para_idx, label in entries:
            if num != expected:
                findings.append({
                    "severity": "WARNING",
                    "code": f"{kind}_NUMBERING_GAP_OR_ORDER",
                    "label": label,
                    "paragraph_index": para_idx,
                    "expected_index": expected,
                    "actual_index": num,
                    "message": (
                        f"{kind} numbering jump at paragraph {para_idx}: found '{label}', "
                        f"expected sequence #{expected} in chapter {chap}."
                    ),
                })
                expected = num + 1
            else:
                expected += 1
    return findings


def _extract_ooxml_fields(paragraph_el: Any) -> List[Dict[str, str]]:
    """Extract SEQ / REF / STYLEREF / PAGEREF instructions from <w:instrText> & <w:fldSimple>."""
    fields: List[Dict[str, str]] = []
    for instr_el in paragraph_el.iter(f"{W_NS}instrText"):
        txt = (instr_el.text or "").strip()
        for m in FIELD_INSTR_RE.finditer(txt):
            fields.append({"kind": m.group(1).upper(), "target": m.group(2)})
    for fld_el in paragraph_el.iter(f"{W_NS}fldSimple"):
        instr = fld_el.get(f"{W_NS}instr", "")
        for m in FIELD_INSTR_RE.finditer(instr):
            fields.append({"kind": m.group(1).upper(), "target": m.group(2)})
    return fields


def _char_shingles(norm_text: str, k: int = 4) -> Set[str]:
    if len(norm_text) <= k:
        return {norm_text} if norm_text else set()
    return {norm_text[i : i + k] for i in range(len(norm_text) - k + 1)}


def detect_internal_repetition(
    paragraphs: Sequence[str],
    *,
    min_chars: int = 24,
    jaccard_threshold: float = 0.80,
    shingle_k: int = 4,
) -> List[Dict[str, Any]]:
    """Detect exact and near-duplicate prose sentences across a thesis.

    Skips short boilerplate/headings (< min_chars after normalization).
    """
    records: List[Tuple[int, str, str, str, Set[str]]] = []
    for p_idx, p_text in enumerate(paragraphs):
        for raw_sent in SENT_SPLIT_RE.split(p_text):
            sent = raw_sent.strip()
            norm = NORM_STRIP_RE.sub("", sent).lower()
            if len(norm) < min_chars:
                continue
            digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
            records.append((p_idx, sent, norm, digest, _char_shingles(norm, k=shingle_k)))

    findings: List[Dict[str, Any]] = []
    seen_pairs: Set[Tuple[int, int]] = set()

    for i in range(len(records)):
        p1, s1, n1, h1, sh1 = records[i]
        for j in range(i + 1, len(records)):
            p2, s2, n2, h2, sh2 = records[j]
            if (p1, p2) in seen_pairs:
                continue
            if h1 == h2:
                seen_pairs.add((p1, p2))
                findings.append({
                    "severity": "WARNING",
                    "code": "INTERNAL_EXACT_REPETITION",
                    "paragraph_a": p1,
                    "paragraph_b": p2,
                    "similarity": 1.0,
                    "excerpt": s1[:80],
                    "message": f"Exact duplicate sentence across paragraphs {p1} and {p2}.",
                })
                continue
            # Quick length-ratio prefilter before Jaccard
            if min(len(n1), len(n2)) / max(len(n1), len(n2)) < jaccard_threshold * 0.85:
                continue
            union = sh1 | sh2
            sim = (len(sh1 & sh2) / len(union)) if union else 0.0
            if sim >= jaccard_threshold:
                seen_pairs.add((p1, p2))
                findings.append({
                    "severity": "WARNING",
                    "code": "INTERNAL_NEAR_REPETITION",
                    "paragraph_a": p1,
                    "paragraph_b": p2,
                    "similarity": round(sim, 3),
                    "excerpt_a": s1[:80],
                    "excerpt_b": s2[:80],
                    "message": f"Near-duplicate sentence (Jaccard={sim:.3f}) across paragraphs {p1} and {p2}.",
                })
    return findings


def audit_crossrefs_docx(
    docx_path: str | Path,
    *,
    repetition_min_chars: int = 24,
    repetition_jaccard: float = 0.80,
) -> Dict[str, Any]:
    """Audit figure/table/equation numbering, dangling cross-refs, broken Word fields,
    and internal near-duplicate sentences in a .docx thesis."""
    doc = Document(str(docx_path))

    fig_defs: List[Tuple[int, str]] = []
    tbl_defs: List[Tuple[int, str]] = []
    eq_defs: List[Tuple[int, str]] = []

    fig_refs: List[Tuple[int, str]] = []
    tbl_refs: List[Tuple[int, str]] = []
    eq_refs: List[Tuple[int, str]] = []

    ooxml_fields: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    prose_paragraphs: List[str] = []

    in_references = False
    for idx, p in enumerate(doc.paragraphs):
        txt = p.text.strip()
        if re.match(r"^参\s*考\s*文\s*献[:：]?$", txt):
            in_references = True
            continue
        if in_references or not txt:
            continue

        prose_paragraphs.append(txt)

        # 1. Word broken cross-reference error strings
        if BROKEN_REF_ERROR_RE.search(txt):
            findings.append({
                "severity": "ERROR",
                "code": "BROKEN_WORD_REF_FIELD",
                "paragraph_index": idx,
                "excerpt": txt[:100],
                "message": f"Broken Word cross-reference error message detected at paragraph {idx}.",
            })

        # 2. OOXML SEQ/REF/STYLEREF field inventory
        p_fields = _extract_ooxml_fields(p._p)
        for f in p_fields:
            ooxml_fields.append({"paragraph_index": idx, **f})

        # 3. Caption & equation definitions vs in-text references
        m_fig_cap = FIG_CAPTION_RE.match(txt)
        m_tbl_cap = TBL_CAPTION_RE.match(txt)
        if m_fig_cap:
            fig_defs.append((idx, _norm_label(m_fig_cap.group(1))))
        elif m_tbl_cap:
            tbl_defs.append((idx, _norm_label(m_tbl_cap.group(1))))
        else:
            m_eq_def = EQ_DEF_RE.search(txt)
            if m_eq_def and not EQ_REF_RE.search(txt):
                eq_defs.append((idx, _norm_label(m_eq_def.group(1))))

            for m in FIG_REF_RE.finditer(txt):
                fig_refs.append((idx, _norm_label(m.group(1))))
            for m in TBL_REF_RE.finditer(txt):
                tbl_refs.append((idx, _norm_label(m.group(1))))
            for m in EQ_REF_RE.finditer(txt):
                eq_refs.append((idx, _norm_label(m.group(1))))

    # Sequence continuity & duplicate checks
    findings.extend(_check_sequence_continuity("FIGURE", fig_defs))
    findings.extend(_check_sequence_continuity("TABLE", tbl_defs))
    findings.extend(_check_sequence_continuity("EQUATION", eq_defs))

    # Dangling cross-reference checks (cited in prose, missing caption/equation definition)
    def _check_dangling(kind: str, defs: List[Tuple[int, str]], refs: List[Tuple[int, str]]) -> None:
        defined_set = {lbl for _, lbl in defs}
        for p_idx, lbl in refs:
            if defined_set and lbl not in defined_set:
                findings.append({
                    "severity": "ERROR",
                    "code": f"DANGLING_{kind}_REF",
                    "label": lbl,
                    "paragraph_index": p_idx,
                    "message": f"Dangling {kind} cross-reference '{lbl}' at paragraph {p_idx} (no matching caption/definition).",
                })

    _check_dangling("FIGURE", fig_defs, fig_refs)
    _check_dangling("TABLE", tbl_defs, tbl_refs)
    _check_dangling("EQUATION", eq_defs, eq_refs)

    # Uncited orphan figures/tables (WARNING)
    fig_ref_set = {lbl for _, lbl in fig_refs}
    tbl_ref_set = {lbl for _, lbl in tbl_refs}
    for p_idx, lbl in fig_defs:
        if lbl not in fig_ref_set:
            findings.append({
                "severity": "WARNING",
                "code": "UNCITED_FIGURE_CAPTION",
                "label": lbl,
                "paragraph_index": p_idx,
                "message": f"Figure '{lbl}' defined at paragraph {p_idx} is never referenced in prose.",
            })
    for p_idx, lbl in tbl_defs:
        if lbl not in tbl_ref_set:
            findings.append({
                "severity": "WARNING",
                "code": "UNCITED_TABLE_CAPTION",
                "label": lbl,
                "paragraph_index": p_idx,
                "message": f"Table '{lbl}' defined at paragraph {p_idx} is never referenced in prose.",
            })

    # Internal near-duplicate sentence detection
    rep_findings = detect_internal_repetition(
        prose_paragraphs,
        min_chars=repetition_min_chars,
        jaccard_threshold=repetition_jaccard,
    )
    findings.extend(rep_findings)

    error_count = sum(1 for f in findings if f["severity"] == "ERROR")
    warning_count = sum(1 for f in findings if f["severity"] == "WARNING")

    return {
        "docx": str(docx_path),
        "passed": error_count == 0,
        "error_count": error_count,
        "warning_count": warning_count,
        "summary": {
            "figures_defined": len(fig_defs),
            "tables_defined": len(tbl_defs),
            "equations_defined": len(eq_defs),
            "ooxml_fields_detected": len(ooxml_fields),
            "internal_repetitions": len(rep_findings),
        },
        "ooxml_fields": ooxml_fields,
        "findings": findings,
    }
