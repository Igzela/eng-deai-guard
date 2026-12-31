"""Report-to-DOCX fuzzy aligner, chapter-stratified A/B Canary sampler & delta comparator.

Clean-room architecture synthesized from tanyaqiongcode/paperlens (MIT):
1. Dual-stage alignment: normalize punctuation/whitespace/full-width chars, build
   8-char shingles (4-char fallback for shorter spans), and rank candidate `.docx`
   paragraphs via IDF-weighted containment `min(containment, 0.5 + 0.5 * idf_cov)`
   so academic boilerplate ('综上所述', '研究表明') never causes false anchoring.
2. Chapter-stratified 2,000-3,000 char A/B Canary sampler: partitions `.docx` by
   headings, skips cover/TOC/references/acknowledgements and PROTECTED formula/field
   paragraphs, allocates proportional chapter quotas with a per-chapter floor, and
   exports deterministic paired A/B `.docx` samples for official CNKI/CQVIP testing.
3. Official Before/After Canary comparator: computes exact Layer 2 red/orange span
   reduction and per-span black-conversion rate.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import unicodedata

from docx import Document

from .ooxml_guard import inspect_docx
from .safe_report_parser import parse_report_path

RE_NON_ALNUM_CJK = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9]+")
RE_CHAPTER_HEADING = re.compile(
    r"^(?:第[一二三四五六七八九十百0-9]+章|\d+(?:\.\d+)?\s+\S)"
)
RE_SKIP_SECTION = re.compile(
    r"^(?:目\s*录|摘\s*要|Abstract|参\s*考\s*文\s*献|致\s*谢|附\s*录|声\s*明)",
    re.IGNORECASE,
)


def normalize_for_alignment(text: str) -> str:
    """Normalize NFKC full-width chars and strip punctuation/whitespace for robust matching."""
    norm = unicodedata.normalize("NFKC", text or "").lower()
    return RE_NON_ALNUM_CJK.sub("", norm)


def make_shingles(norm_text: str, k: int = 8) -> Set[str]:
    """Generate overlapping character shingles with graceful fallback for short strings."""
    n = len(norm_text)
    if n == 0:
        return set()
    eff_k = k if n >= k else max(4, n)
    if n < eff_k:
        return {norm_text}
    return {norm_text[i : i + eff_k] for i in range(n - eff_k + 1)}


def _build_shingle_idf(doc_shingle_sets: Sequence[Set[str]]) -> Dict[str, float]:
    n_docs = max(1, len(doc_shingle_sets))
    df: Counter[str] = Counter()
    for s_set in doc_shingle_sets:
        for sh in s_set:
            df[sh] += 1
    return {sh: math.log((n_docs + 1.0) / (cnt + 1.0)) + 1.0 for sh, cnt in df.items()}


def align_report_to_docx(
    report_or_spans: str | Path | Sequence[Dict[str, Any]],
    docx_path: str | Path,
    *,
    shingle_k: int = 8,
    min_score: float = 0.30,
    min_norm_chars: int = 6,
) -> Dict[str, Any]:
    """Match CNKI/CQVIP flagged report spans back to exact .docx paragraph indices."""
    if isinstance(report_or_spans, (str, Path)):
        parsed = parse_report_path(report_or_spans)
        spans = parsed["spans"]
    else:
        spans = list(report_or_spans)

    inspection = inspect_docx(docx_path)
    doc = Document(str(docx_path))
    status_by_idx = {p["index"]: p for p in inspection["paragraphs"]}

    para_norms: List[str] = []
    para_shingles_8: List[Set[str]] = []
    para_shingles_4: List[Set[str]] = []
    for p in doc.paragraphs:
        norm = normalize_for_alignment(p.text)
        para_norms.append(norm)
        para_shingles_8.append(make_shingles(norm, k=shingle_k))
        para_shingles_4.append(make_shingles(norm, k=4))

    idf_8 = _build_shingle_idf(para_shingles_8)
    idf_4 = _build_shingle_idf(para_shingles_4)

    alignments: List[Dict[str, Any]] = []
    unmatched: List[Dict[str, Any]] = []
    rewrite_targets: Dict[int, List[Dict[str, Any]]] = {}

    for span_idx, span in enumerate(spans):
        text = str(span.get("text", ""))
        level = str(span.get("level", "red"))
        norm_q = normalize_for_alignment(text)
        if len(norm_q) < min_norm_chars:
            unmatched.append({"span_index": span_idx, "level": level, "text": text, "reason": "too_short"})
            continue

        use_k4 = len(norm_q) < shingle_k
        q_shingles = make_shingles(norm_q, k=4 if use_k4 else shingle_k)
        p_shingle_list = para_shingles_4 if use_k4 else para_shingles_8
        idf_map = idf_4 if use_k4 else idf_8

        q_idf_total = sum(idf_map.get(sh, 1.0) for sh in q_shingles) or 1.0
        best_idx: Optional[int] = None
        best_score = 0.0

        for idx, p_sh in enumerate(p_shingle_list):
            if not p_sh:
                continue
            inter = q_shingles & p_sh
            if not inter:
                continue
            containment = len(inter) / min(len(q_shingles), len(p_sh))
            idf_cov = sum(idf_map.get(sh, 1.0) for sh in inter) / q_idf_total
            # IDF-gated containment (paperlens clean-room formula)
            score = min(containment, 0.5 + 0.5 * idf_cov)
            if score > best_score:
                best_score = score
                best_idx = idx

        if best_idx is not None and best_score >= min_score:
            p_meta = status_by_idx.get(best_idx, {"status": "UNKNOWN", "reasons": []})
            entry = {
                "span_index": span_idx,
                "level": level,
                "paragraph_index": best_idx,
                "paragraph_status": p_meta["status"],
                "protection_reasons": p_meta.get("reasons", []),
                "score": round(best_score, 4),
                "span_text": text,
                "action": "AUTO_REWRITE_CANDIDATE"
                if p_meta["status"] == "SAFE_PROSE"
                else "MANUAL_REVIEW_PROTECTED",
            }
            alignments.append(entry)
            rewrite_targets.setdefault(best_idx, []).append(entry)
        else:
            unmatched.append(
                {
                    "span_index": span_idx,
                    "level": level,
                    "text": text,
                    "best_score": round(best_score, 4),
                    "reason": "below_threshold",
                }
            )

    safe_target_indices = sorted(
        idx
        for idx, items in rewrite_targets.items()
        if items and items[0]["paragraph_status"] == "SAFE_PROSE"
    )
    protected_target_indices = sorted(
        idx
        for idx, items in rewrite_targets.items()
        if items and items[0]["paragraph_status"] != "SAFE_PROSE"
    )

    return {
        "docx": str(docx_path),
        "total_spans": len(spans),
        "matched_count": len(alignments),
        "unmatched_count": len(unmatched),
        "safe_target_paragraphs": safe_target_indices,
        "protected_target_paragraphs": protected_target_indices,
        "alignments": alignments,
        "unmatched": unmatched,
    }


def _is_heading_paragraph(para: Any) -> bool:
    style_name = (getattr(getattr(para, "style", None), "name", "") or "").lower()
    if "heading" in style_name or "标题" in style_name:
        return True
    txt = para.text.strip()
    if 2 <= len(txt) <= 40 and RE_CHAPTER_HEADING.match(txt):
        return True
    return False


def _visible_char_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def build_canary_sample(
    docx_path: str | Path,
    out_docx: str | Path,
    *,
    manifest_out: Optional[str | Path] = None,
    target_chars: int = 2500,
    min_chars: int = 2000,
    max_chars: int = 3000,
    seed: int = 42,
    min_para_chars: int = 40,
) -> Dict[str, Any]:
    """Deterministically sample a chapter-balanced 2,000-3,000 char SAFE_PROSE Canary .docx."""
    inspection = inspect_docx(docx_path)
    status_by_idx = {p["index"]: p["status"] for p in inspection["paragraphs"]}
    doc = Document(str(docx_path))

    chapters: Dict[str, List[Tuple[int, str, int]]] = {}
    current_chapter = "正文"
    skip_current = False

    for idx, para in enumerate(doc.paragraphs):
        txt = para.text.strip()
        if not txt:
            continue
        if _is_heading_paragraph(para):
            if RE_SKIP_SECTION.match(txt):
                skip_current = True
            else:
                skip_current = False
                current_chapter = txt
            continue
        if skip_current:
            continue
        if status_by_idx.get(idx) != "SAFE_PROSE":
            continue
        c_len = _visible_char_len(txt)
        if c_len < min_para_chars:
            continue
        chapters.setdefault(current_chapter, []).append((idx, txt, c_len))

    rng = random.Random(seed)
    chapter_names = list(chapters.keys())
    selected: List[Tuple[int, str, str, int]] = []  # (idx, chapter, text, c_len)
    selected_ids: Set[int] = set()
    total_chars = 0

    # Round 1: per-chapter floor (at least 1 paragraph per chapter if budget allows)
    pools: Dict[str, List[Tuple[int, str, int]]] = {}
    for ch in chapter_names:
        items = list(chapters[ch])
        rng.shuffle(items)
        pools[ch] = items
        if items and (total_chars + items[0][2]) <= max_chars:
            idx, txt, c_len = items.pop(0)
            selected.append((idx, ch, txt, c_len))
            selected_ids.add(idx)
            total_chars += c_len

    # Round 2: round-robin proportional fill until target_chars reached
    progress = True
    while progress and total_chars < target_chars:
        progress = False
        for ch in chapter_names:
            if total_chars >= target_chars:
                break
            while pools[ch]:
                idx, txt, c_len = pools[ch].pop(0)
                if idx in selected_ids:
                    continue
                if total_chars + c_len <= max_chars:
                    selected.append((idx, ch, txt, c_len))
                    selected_ids.add(idx)
                    total_chars += c_len
                    progress = True
                    break

    selected.sort(key=lambda item: item[0])

    # Export clean Canary .docx preserving paragraph order
    out_doc = Document()
    for _, _, txt, _ in selected:
        out_doc.add_paragraph(txt)
    out_path = Path(out_docx)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_doc.save(str(out_path))

    joined_text = "\n".join(txt for _, _, txt, _ in selected)
    sample_sha256 = hashlib.sha256(joined_text.encode("utf-8")).hexdigest()

    chapter_breakdown: Dict[str, Dict[str, int]] = {}
    for _, ch, _, c_len in selected:
        slot = chapter_breakdown.setdefault(ch, {"paragraphs": 0, "chars": 0})
        slot["paragraphs"] += 1
        slot["chars"] += c_len

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_docx": str(docx_path),
        "canary_docx": str(out_path),
        "seed": seed,
        "target_range": [min_chars, max_chars],
        "in_target_range": min_chars <= total_chars <= max_chars,
        "total_chars": total_chars,
        "selected_para_indices": [item[0] for item in selected],
        "chapter_breakdown": chapter_breakdown,
        "sample_sha256": sample_sha256,
        "note": "Layer 2 官方小样本 A/B 探针：请将本文件送检学校指定知网/维普平台作为基线 A，改写后用同一 manifest 提取配对样本 B 复测。",
    }

    if manifest_out is not None:
        m_path = Path(manifest_out)
        m_path.parent.mkdir(parents=True, exist_ok=True)
        m_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return manifest


def extract_paired_canary(
    rewritten_docx: str | Path,
    manifest_path: str | Path,
    out_docx: str | Path,
) -> Dict[str, Any]:
    """Extract exact same paragraph IDs from rewritten .docx for paired official A/B testing."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    indices: List[int] = [int(i) for i in manifest["selected_para_indices"]]

    doc = Document(str(rewritten_docx))
    out_doc = Document()
    extracted_texts: List[str] = []
    missing_indices: List[int] = []

    for idx in indices:
        if 0 <= idx < len(doc.paragraphs):
            txt = doc.paragraphs[idx].text.strip()
            out_doc.add_paragraph(txt)
            extracted_texts.append(txt)
        else:
            missing_indices.append(idx)

    out_path = Path(out_docx)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_doc.save(str(out_path))

    total_chars = sum(_visible_char_len(t) for t in extracted_texts)
    return {
        "rewritten_docx": str(rewritten_docx),
        "paired_canary_docx": str(out_path),
        "matched_indices": len(extracted_texts),
        "missing_indices": missing_indices,
        "total_chars": total_chars,
        "sample_sha256": hashlib.sha256("\n".join(extracted_texts).encode("utf-8")).hexdigest(),
    }


def compare_canary_reports(
    before_report: str | Path | Dict[str, Any],
    after_report: str | Path | Dict[str, Any],
) -> Dict[str, Any]:
    """Compare official Before vs After CNKI/CQVIP Canary reports to quantify real Layer 2 drop."""
    before = parse_report_path(before_report) if isinstance(before_report, (str, Path)) else before_report
    after = parse_report_path(after_report) if isinstance(after_report, (str, Path)) else after_report

    b_red = int(before.get("red_count", 0))
    a_red = int(after.get("red_count", 0))
    b_orange = int(before.get("orange_count", 0))
    a_orange = int(after.get("orange_count", 0))

    b_chars = sum(_visible_char_len(s.get("text", "")) for s in before.get("spans", []))
    a_chars = sum(_visible_char_len(s.get("text", "")) for s in after.get("spans", []))

    red_reduction_rate = round((b_red - a_red) / b_red, 4) if b_red > 0 else 0.0
    char_reduction_rate = round((b_chars - a_chars) / b_chars, 4) if b_chars > 0 else 0.0

    verdict = (
        "EFFECTIVE_DROP"
        if (b_chars > 0 and char_reduction_rate >= 0.30)
        else ("MARGINAL_OR_NO_DROP" if b_chars > 0 else "NO_BASELINE_FLAGS")
    )

    return {
        "before": {"red_count": b_red, "orange_count": b_orange, "flagged_chars": b_chars},
        "after": {"red_count": a_red, "orange_count": a_orange, "flagged_chars": a_chars},
        "delta": {
            "red_span_delta": a_red - b_red,
            "orange_span_delta": a_orange - b_orange,
            "flagged_chars_delta": a_chars - b_chars,
            "red_black_conversion_rate": red_reduction_rate,
            "flagged_char_reduction_rate": char_reduction_rate,
        },
        "verdict": verdict,
        "note": "Layer 2 官方探针对比结果：仅当实测转黑率达标且工科零损耗全通过时，再放量改写全稿。",
    }
