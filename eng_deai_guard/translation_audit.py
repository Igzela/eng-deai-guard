"""Clean-room EN->ZH foreign-paper translation auditor (paragraph-aligned parity,
heat-exchanger terminology lock, cross-paragraph term consistency, Chinese
translationese detector, and non-destructive Word <w:comment> export).

Clean-room design principles inspired by permissive open-source references:
- Paragraph-aligned source->target numerical/unit/bracket/length-ratio QA &
  cross-segment glossary consistency (inspired by 863683348/dsh-plugin-translation, MIT).
- Document-level terminology consistency & verbatim citation/equation/figure
  preservation (inspired by Vaquill-AI/legal-mt-benchmark, Apache-2.0).
- Deterministic Chinese translationese ("机翻味 / 翻译腔") morphology patterns
  (inspired by geyadawang-boop/humanize-writing, Apache-2.0).
- Half-width punctuation mixed into CJK prose detection (inspired by
  LouisHouse5/docx-formatter, Apache-2.0).

Zero third-party runtime dependencies beyond python-docx and lxml (already in requirements.txt).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from docx import Document

from .bilingual_audit import (
    CJK_RUN_RE,
    EN_NUMBER_WORDS,
    EN_WORD_RE,
    extract_bilingual_entities,
)
from .ooxml_comments import attach_docx_comments

# ---------------------------------------------------------------------------
# 1. Built-in EN -> ZH Heat-Exchanger / Process-Equipment Glossary
# ---------------------------------------------------------------------------
# Each entry maps lowercase canonical EN term -> {"accepted": [...], "forbidden": [...]}
# Designed specifically for shell-and-tube heat exchanger / thermal-fluid papers
# (e.g., Li et al., Energies 2025, 18(18): 4955).

DEFAULT_EN_TO_ZH_GLOSSARY: Dict[str, Dict[str, List[str]]] = {
    "shell-and-tube heat exchanger": {
        "accepted": ["管壳式换热器", "壳管式换热器"],
        "forbidden": [],
    },
    "fixed tubesheet heat exchanger": {
        "accepted": ["固定管板式换热器"],
        "forbidden": [],
    },
    "kerosene cooler": {
        "accepted": ["煤油冷却器"],
        "forbidden": [],
    },
    "segmental baffle": {
        "accepted": ["弓形折流板", "单弓形折流板"],
        "forbidden": ["分段挡板", "扇形挡板"],
    },
    "helical baffle": {
        "accepted": ["螺旋折流板"],
        "forbidden": ["螺旋挡板"],
    },
    "baffle cut": {
        "accepted": ["折流板缺口率", "折流板切口率", "缺口率", "切口率"],
        "forbidden": ["挡板切割", "挡板切口"],
    },
    "baffle spacing": {
        "accepted": ["折流板间距"],
        "forbidden": ["挡板间距"],
    },
    "baffle pitch": {
        "accepted": ["折流板间距"],
        "forbidden": ["挡板间距"],
    },
    "baffle": {
        "accepted": ["折流板"],
        "forbidden": ["挡板", "隔板"],
    },
    "fouling resistance": {
        "accepted": ["污垢热阻"],
        "forbidden": ["污垢阻力", "结垢阻力"],
    },
    "fouling factor": {
        "accepted": ["污垢热阻", "污垢系数"],
        "forbidden": ["污垢阻力"],
    },
    "overall heat transfer coefficient": {
        "accepted": ["总传热系数"],
        "forbidden": [],
    },
    "heat transfer coefficient": {
        "accepted": ["传热系数", "换热系数"],
        "forbidden": [],
    },
    "heat transfer area": {
        "accepted": ["传热面积", "换热面积"],
        "forbidden": [],
    },
    "pressure drop": {
        "accepted": ["压降", "压力降", "阻力降"],
        "forbidden": [],
    },
    "shell-side": {
        "accepted": ["壳程", "壳侧"],
        "forbidden": [],
    },
    "shell side": {
        "accepted": ["壳程", "壳侧"],
        "forbidden": [],
    },
    "tube-side": {
        "accepted": ["管程", "管侧"],
        "forbidden": [],
    },
    "tube side": {
        "accepted": ["管程", "管侧"],
        "forbidden": [],
    },
    "tubesheet": {
        "accepted": ["管板"],
        "forbidden": ["管片", "管张"],
    },
    "tube sheet": {
        "accepted": ["管板"],
        "forbidden": ["管片", "管张"],
    },
    "expansion joint": {
        "accepted": ["膨胀节"],
        "forbidden": ["伸缩缝"],
    },
    "ellipsoidal head": {
        "accepted": ["椭圆封头", "椭圆形封头"],
        "forbidden": [],
    },
    "impingement plate": {
        "accepted": ["防冲板"],
        "forbidden": [],
    },
    "tie rod": {
        "accepted": ["拉杆"],
        "forbidden": [],
    },
    "saddle support": {
        "accepted": ["鞍式支座", "鞍座"],
        "forbidden": [],
    },
    "thermal resistance": {
        "accepted": ["热阻"],
        "forbidden": ["热阻力"],
    },
    "nusselt number": {
        "accepted": ["努塞尔数", "Nu数", "Nu"],
        "forbidden": [],
    },
    "reynolds number": {
        "accepted": ["雷诺数", "Re数", "Re"],
        "forbidden": [],
    },
    "prandtl number": {
        "accepted": ["普朗特数", "Pr数", "Pr"],
        "forbidden": [],
    },
    "logarithmic mean temperature difference": {
        "accepted": ["对数平均温差", "LMTD"],
        "forbidden": [],
    },
    "heat duty": {
        "accepted": ["热负荷"],
        "forbidden": [],
    },
    "heat load": {
        "accepted": ["热负荷"],
        "forbidden": [],
    },
    "mass flow rate": {
        "accepted": ["质量流量"],
        "forbidden": [],
    },
    "friction factor": {
        "accepted": ["摩擦系数", "摩擦因子", "阻力系数"],
        "forbidden": [],
    },
    "fluid-induced vibration": {
        "accepted": ["流体诱导振动", "流致振动"],
        "forbidden": [],
    },
    "flow-induced vibration": {
        "accepted": ["流致振动", "流体诱导振动"],
        "forbidden": [],
    },
    "computational fluid dynamics": {
        "accepted": ["计算流体力学", "计算流体动力学", "CFD"],
        "forbidden": [],
    },
    "wall temperature difference": {
        "accepted": ["壁温差"],
        "forbidden": [],
    },
    "hydrostatic test": {
        "accepted": ["水压试验", "液压试验"],
        "forbidden": [],
    },
}


def load_en_zh_glossary(
    glossary_path: Optional[str | Path] = None,
) -> Dict[str, Dict[str, List[str]]]:
    """Return built-in EN->ZH glossary merged with optional JSON override.

    Custom JSON supports either:
      {"baffle": ["折流板"]}
    or:
      {"baffle": {"accepted": ["折流板"], "forbidden": ["挡板"]}}
    """
    merged: Dict[str, Dict[str, List[str]]] = {
        k: {"accepted": list(v["accepted"]), "forbidden": list(v["forbidden"])}
        for k, v in DEFAULT_EN_TO_ZH_GLOSSARY.items()
    }
    if glossary_path:
        raw = json.loads(Path(glossary_path).read_text(encoding="utf-8"))
        for en_term, spec in raw.items():
            key = str(en_term).strip().lower()
            if not key:
                continue
            if isinstance(spec, dict):
                acc = [str(x).strip() for x in spec.get("accepted", []) if str(x).strip()]
                forb = [str(x).strip() for x in spec.get("forbidden", []) if str(x).strip()]
                if acc or forb:
                    merged[key] = {"accepted": acc, "forbidden": forb}
            elif isinstance(spec, str):
                acc = [x.strip() for x in re.split(r"[;/]", spec) if x.strip()]
                if acc:
                    merged[key] = {"accepted": acc, "forbidden": []}
            else:
                acc = [str(x).strip() for x in spec if str(x).strip()]
                if acc:
                    merged[key] = {"accepted": acc, "forbidden": []}
    return merged


# ---------------------------------------------------------------------------
# 2. Figure / Table / Equation Reference Parity Extractors
# ---------------------------------------------------------------------------

EN_FIG_RE = re.compile(r"\b(?:Figures?|Figs?\.)\s*(\d+(?:[.\-]\d+)?)", re.IGNORECASE)
EN_TAB_RE = re.compile(r"\b(?:Tables?|Tabs?\.)\s*(\d+(?:[.\-]\d+)?)", re.IGNORECASE)
EN_EQ_RE = re.compile(r"\b(?:Equations?|Eqs?\.)\s*\(?(\d+(?:[.\-]\d+)?)\)?", re.IGNORECASE)

ZH_FIG_RE = re.compile(r"图\s*(\d+(?:[.\-－—]\d+)?)")
ZH_TAB_RE = re.compile(r"表\s*(\d+(?:[.\-－—]\d+)?)")
ZH_EQ_RE = re.compile(r"(?:公式|式)\s*[（(]?\s*(\d+(?:[.\-－—]\d+)?)\s*[）)]?")


def _norm_ref_num(raw: str) -> str:
    return re.sub(r"[－—\-]", ".", raw.strip())


def extract_crossref_nums(text: str, lang: str) -> Dict[str, Counter]:
    if lang == "en":
        figs = Counter(_norm_ref_num(m.group(1)) for m in EN_FIG_RE.finditer(text))
        tabs = Counter(_norm_ref_num(m.group(1)) for m in EN_TAB_RE.finditer(text))
        eqs = Counter(_norm_ref_num(m.group(1)) for m in EN_EQ_RE.finditer(text))
    else:
        figs = Counter(_norm_ref_num(m.group(1)) for m in ZH_FIG_RE.finditer(text))
        tabs = Counter(_norm_ref_num(m.group(1)) for m in ZH_TAB_RE.finditer(text))
        eqs = Counter(_norm_ref_num(m.group(1)) for m in ZH_EQ_RE.finditer(text))
    return {"figures": figs, "tables": tabs, "equations": eqs}


# ---------------------------------------------------------------------------
# 3. Deterministic Chinese Translationese ("机翻味 / 翻译腔") Detector
# ---------------------------------------------------------------------------

TRANSLATIONESE_PATTERNS: Tuple[Tuple[str, str, re.Pattern[str]], ...] = (
    (
        "PASSIVE_TRANSLATIONESE",
        "典型英文被动语态直译（建议改为主动工程表述或无主句）",
        re.compile(
            r"它被发现|被观察到|被广泛应用于|被认为是一种|可以被看作|被证明是|被用来|被用于对"
        ),
    ),
    (
        "CALQUE_CONNECTOR",
        "机械翻译衔接套话（建议删去空泛过渡，直接切入工程因果）",
        re.compile(
            r"为了实现这一目标|通过这样做|在此背景下|在[\u4e00-\u9fff]{2,10}的背景下"
            r"|值得注意的是|显而易见的是|毫无疑问的是|综上所述，可以看出|此外，还应该指出的是"
        ),
    ),
    (
        "NOMINALIZATION_CALQUE",
        "英文名词化结构直译（如“导致了……的增加”，建议改用动词直述）",
        re.compile(
            r"导致了[\u4e00-\u9fff]{1,10}的(?:增加|减少|提高|降低|改善|恶化)"
            r"|实现了对[\u4e00-\u9fff]{1,10}的(?:优化|提升|控制|预测)"
            r"|进行了[\u4e00-\u9fff]{1,8}的(?:研究|分析|探讨|评估|模拟)"
        ),
    ),
    (
        "WHEN_CALQUE",
        "“当……的时候”直译 when 从句（建议精简为“……时”）",
        re.compile(r"当[\u4e00-\u9fff0-9A-Za-z，、]{2,20}的时候"),
    ),
)

ZH_CLAUSE_SPLIT_RE = re.compile(r"[。！？；\n]+")
ZH_SUBCLAUSE_SPLIT_RE = re.compile(r"[，。！？；、\n]+")
# Half-width comma/semicolon/question/exclamation directly adjacent to CJK
HALFWIDTH_PUNCT_IN_ZH_RE = re.compile(
    r"(?:[\u4e00-\u9fff]\s*[,;!?]|[,;!?]\s*[\u4e00-\u9fff])"
)


def detect_translationese_zh(
    text: str,
    *,
    max_de_per_clause: int = 4,
    max_clause_chars: int = 60,
) -> Dict[str, Any]:
    """Detect deterministic Chinese translationese patterns and half-width punctuation."""
    findings: List[Dict[str, Any]] = []
    cjk_chars = sum(len(m) for m in CJK_RUN_RE.findall(text))

    for code, advice, pat in TRANSLATIONESE_PATTERNS:
        for m in pat.finditer(text):
            findings.append({
                "code": code,
                "severity": "WARNING",
                "span": m.group(0),
                "message": f"{advice}：「{m.group(0)}」",
            })

    # Excessive "的" chain in a single sentence/clause
    for clause in ZH_CLAUSE_SPLIT_RE.split(text):
        c = clause.strip()
        if not c:
            continue
        de_count = c.count("的")
        if de_count >= max_de_per_clause:
            findings.append({
                "code": "EXCESSIVE_DE_CHAIN",
                "severity": "WARNING",
                "span": c[:40] + ("…" if len(c) > 40 else ""),
                "message": f"单句“的”字连用 {de_count} 次（>= {max_de_per_clause}），存在定语堆砌翻译腔，建议拆句",
            })

    # Overly long unbroken subclause (> max_clause_chars CJK chars)
    for sub in ZH_SUBCLAUSE_SPLIT_RE.split(text):
        sub_cjk = sum(len(m) for m in CJK_RUN_RE.findall(sub))
        if sub_cjk > max_clause_chars:
            findings.append({
                "code": "OVERLONG_ZH_CLAUSE",
                "severity": "WARNING",
                "span": sub.strip()[:40] + "…",
                "message": f"单个译文分句长达 {sub_cjk} 汉字（> {max_clause_chars}），建议按中文工科习惯断句",
            })

    # Half-width punctuation mixed directly next to Chinese characters
    for m in HALFWIDTH_PUNCT_IN_ZH_RE.finditer(text):
        findings.append({
            "code": "HALFWIDTH_PUNCT_IN_ZH",
            "severity": "WARNING",
            "span": m.group(0),
            "message": f"中文语境混入英文半角标点「{m.group(0)}」，建议统一为全角标点",
        })

    rate_per_1k = round((len(findings) / cjk_chars) * 1000.0, 2) if cjk_chars > 0 else 0.0
    return {
        "cjk_chars": cjk_chars,
        "total_hits": len(findings),
        "rate_per_1k_chars": rate_per_1k,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# 4. Paragraph-Aligned EN -> ZH Translation Audit
# ---------------------------------------------------------------------------

def _en_term_regex(term: str) -> re.Pattern[str]:
    """Match English term (and optional regular plural -s/-es) at word boundaries."""
    escaped = re.escape(term)
    # Allow optional plural 's' on the final word if it doesn't already end in 's'
    suffix = r"(?:e?s)?" if not term.endswith("s") else ""
    return re.compile(rf"(?<![A-Za-z0-9]){escaped}{suffix}(?![A-Za-z0-9])", re.IGNORECASE)


def audit_translation_pair(
    en_paragraphs: Sequence[str],
    zh_paragraphs: Sequence[str],
    *,
    glossary: Optional[Mapping[str, Mapping[str, Sequence[str]]]] = None,
    strict_glossary: bool = False,
    length_ratio_band: Tuple[float, float] = (1.1, 3.0),
) -> Dict[str, Any]:
    """Audit paragraph-aligned EN source vs ZH translation."""
    active_glossary = glossary if glossary is not None else DEFAULT_EN_TO_ZH_GLOSSARY
    # Sort EN terms longest-first so compound terms (e.g. 'segmental baffle') match before 'baffle'
    sorted_terms = sorted(active_glossary.keys(), key=len, reverse=True)
    term_regexes = {t: _en_term_regex(t) for t in sorted_terms}

    global_errors: List[Dict[str, Any]] = []
    global_warnings: List[Dict[str, Any]] = []

    if len(en_paragraphs) != len(zh_paragraphs):
        global_errors.append({
            "code": "PARAGRAPH_COUNT_MISMATCH",
            "severity": "ERROR",
            "en_count": len(en_paragraphs),
            "zh_count": len(zh_paragraphs),
            "message": f"中英文段落数未对齐：英文 {len(en_paragraphs)} 段 vs 中文 {len(zh_paragraphs)} 段",
        })

    pair_count = min(len(en_paragraphs), len(zh_paragraphs))
    paragraph_reports: List[Dict[str, Any]] = []
    # Track matched accepted ZH variant per EN term across paragraphs for consistency check
    doc_term_usage: Dict[str, Dict[str, List[int]]] = defaultdict(lambda: defaultdict(list))

    total_errors = len(global_errors)
    total_warnings = len(global_warnings)
    total_translationese_hits = 0

    for idx in range(pair_count):
        en_p = en_paragraphs[idx].strip()
        zh_p = zh_paragraphs[idx].strip()
        if not en_p and not zh_p:
            continue

        p_errors: List[Dict[str, Any]] = []
        p_warnings: List[Dict[str, Any]] = []

        # 4.1 Hard entity parity (standards, models, materials, citations, numbers, units)
        # Mask Fig/Tab/Eq refs first so 'Fig. 2.1' vs '图 2-1' is verified by crossref parity without NUM_RE noise
        en_for_ent = EN_EQ_RE.sub(" ", EN_TAB_RE.sub(" ", EN_FIG_RE.sub(" ", en_p)))
        zh_for_ent = ZH_EQ_RE.sub(" ", ZH_TAB_RE.sub(" ", ZH_FIG_RE.sub(" ", zh_p)))
        en_ent = extract_bilingual_entities(en_for_ent)
        zh_ent = extract_bilingual_entities(zh_for_ent)

        en_lower = en_p.lower()
        en_word_nums: Counter = Counter()
        for w, d in EN_NUMBER_WORDS.items():
            hits = re.findall(rf"\b{re.escape(w)}\b", en_lower)
            if hits:
                en_word_nums[d] += len(hits)

        for field_name in ("standards", "models", "materials", "citations"):
            en_c: Counter = getattr(en_ent, field_name)
            zh_c: Counter = getattr(zh_ent, field_name)
            missing = en_c - zh_c
            extra = zh_c - en_c
            if missing:
                p_errors.append({
                    "code": f"MISSING_{field_name.upper()}_IN_ZH",
                    "severity": "ERROR",
                    "items": dict(missing),
                    "message": f"译文漏掉英文原文中的 {field_name}：{dict(missing)}",
                })
            if extra:
                p_errors.append({
                    "code": f"EXTRA_{field_name.upper()}_IN_ZH",
                    "severity": "ERROR",
                    "items": dict(extra),
                    "message": f"译文出现英文原文中不存在的 {field_name}：{dict(extra)}",
                })

        # Numbers parity (account for spelled-out small English integers)
        en_nums_aug = en_ent.numbers + en_word_nums
        missing_nums = en_ent.numbers - zh_ent.numbers
        extra_nums = zh_ent.numbers - en_nums_aug
        if missing_nums:
            p_errors.append({
                "code": "MISSING_NUMBERS_IN_ZH",
                "severity": "ERROR",
                "items": dict(missing_nums),
                "message": f"译文缺失英文原文数值：{dict(missing_nums)}",
            })
        if extra_nums:
            p_errors.append({
                "code": "EXTRA_NUMBERS_IN_ZH",
                "severity": "ERROR",
                "items": dict(extra_nums),
                "message": f"译文多出或篡改了数值：{dict(extra_nums)}",
            })

        # Physical units parity
        missing_units = en_ent.units - zh_ent.units
        extra_units = zh_ent.units - en_ent.units
        if missing_units:
            p_errors.append({
                "code": "MISSING_UNITS_IN_ZH",
                "severity": "ERROR",
                "items": dict(missing_units),
                "message": f"译文缺失物理单位：{dict(missing_units)}",
            })
        if extra_units:
            p_errors.append({
                "code": "EXTRA_UNITS_IN_ZH",
                "severity": "ERROR",
                "items": dict(extra_units),
                "message": f"译文多出或改动了物理单位：{dict(extra_units)}",
            })

        # 4.2 Figure / Table / Equation reference parity
        en_refs = extract_crossref_nums(en_p, "en")
        zh_refs = extract_crossref_nums(zh_p, "zh")
        for ref_kind, label in (("figures", "图号"), ("tables", "表号"), ("equations", "公式号")):
            miss_r = en_refs[ref_kind] - zh_refs[ref_kind]
            extra_r = zh_refs[ref_kind] - en_refs[ref_kind]
            if miss_r:
                p_errors.append({
                    "code": f"MISSING_{ref_kind.upper()}_REF_IN_ZH",
                    "severity": "ERROR",
                    "items": dict(miss_r),
                    "message": f"译文漏掉{label}引用：{dict(miss_r)}",
                })
            if extra_r:
                p_errors.append({
                    "code": f"EXTRA_{ref_kind.upper()}_REF_IN_ZH",
                    "severity": "ERROR",
                    "items": dict(extra_r),
                    "message": f"译文{label}引用与原文不一致：{dict(extra_r)}",
                })

        # 4.3 EN -> ZH Glossary Lock & Mistranslation Guard
        matched_spans: List[Tuple[int, int]] = []
        for en_term in sorted_terms:
            m = term_regexes[en_term].search(en_p)
            if not m:
                continue
            # Skip shorter sub-term if completely covered by an already-matched longer compound term
            span = (m.start(), m.end())
            if any(s <= span[0] and span[1] <= e for s, e in matched_spans):
                continue
            matched_spans.append(span)

            spec = active_glossary[en_term]
            accepted = list(spec.get("accepted", []))
            forbidden = list(spec.get("forbidden", []))

            matched_zh = [z for z in accepted if z in zh_p]
            hit_forbidden = [z for z in forbidden if z in zh_p]

            if matched_zh:
                # Record the primary matched ZH variant for cross-paragraph consistency
                doc_term_usage[en_term][matched_zh[0]].append(idx)
            elif hit_forbidden:
                p_errors.append({
                    "code": "GLOSSARY_MISTRANSLATION",
                    "severity": "ERROR",
                    "en_term": en_term,
                    "found": hit_forbidden,
                    "expected": accepted,
                    "message": f"专业术语误译：「{en_term}」被译为 {hit_forbidden}，工科规范应为 {accepted}",
                })
            elif accepted:
                issue = {
                    "code": "MISSING_ZH_TERM",
                    "severity": "ERROR" if strict_glossary else "WARNING",
                    "en_term": en_term,
                    "expected": accepted,
                    "message": f"术语核对提示：原文出现「{en_term}」，译文未命中推荐译法 {accepted}",
                }
                if strict_glossary:
                    p_errors.append(issue)
                else:
                    p_warnings.append(issue)

        # 4.4 Chinese translationese & half-width punctuation
        trans_res = detect_translationese_zh(zh_p)
        total_translationese_hits += trans_res["total_hits"]
        p_warnings.extend(trans_res["findings"])

        # 4.5 Length ratio check (CJK chars / EN words) for substantive paragraphs
        en_words = len(EN_WORD_RE.findall(en_p))
        zh_cjk = trans_res["cjk_chars"]
        ratio = round(zh_cjk / en_words, 2) if en_words > 0 else 0.0
        if en_words >= 15 and (ratio < length_ratio_band[0] or ratio > length_ratio_band[1]):
            p_warnings.append({
                "code": "ZH_EN_LENGTH_RATIO_OUT_OF_RANGE",
                "severity": "WARNING",
                "ratio": ratio,
                "en_words": en_words,
                "zh_cjk_chars": zh_cjk,
                "message": (
                    f"中英篇幅比异常（{zh_cjk} 汉字 / {en_words} 词 = {ratio}，"
                    f"常规区间 {length_ratio_band[0]}–{length_ratio_band[1]}），请排查漏译或增译"
                ),
            })

        total_errors += len(p_errors)
        total_warnings += len(p_warnings)
        paragraph_reports.append({
            "pair_index": idx,
            "en_words": en_words,
            "zh_cjk_chars": zh_cjk,
            "zh_en_ratio": ratio,
            "errors": p_errors,
            "warnings": p_warnings,
            "passed": len(p_errors) == 0,
        })

    # 4.6 Document-level cross-paragraph terminology consistency check
    term_inconsistencies: List[Dict[str, Any]] = []
    for en_term, variant_map in sorted(doc_term_usage.items()):
        if len(variant_map) > 1:
            detail = {v: idxs for v, idxs in variant_map.items()}
            w = {
                "code": "TERM_INCONSISTENCY_ACROSS_PARAGRAPHS",
                "severity": "WARNING",
                "en_term": en_term,
                "variants": detail,
                "message": f"全文术语译法不统一：「{en_term}」在不同段落分别译为 {detail}，建议全文统一为同一标准术语",
            }
            term_inconsistencies.append(w)
            global_warnings.append(w)
            total_warnings += 1

    return {
        "passed": total_errors == 0,
        "en_paragraph_count": len(en_paragraphs),
        "zh_paragraph_count": len(zh_paragraphs),
        "aligned_pairs_checked": len(paragraph_reports),
        "error_count": total_errors,
        "warning_count": total_warnings,
        "translationese_hits": total_translationese_hits,
        "term_inconsistencies": term_inconsistencies,
        "global_errors": global_errors,
        "global_warnings": global_warnings,
        "paragraphs": paragraph_reports,
    }


# ---------------------------------------------------------------------------
# 5. File Loader & Non-Destructive Word <w:comment> Annotation Entrypoint
# ---------------------------------------------------------------------------

def _load_paragraphs_with_indices(path: str | Path) -> Tuple[List[str], List[int], bool]:
    """Load non-empty paragraphs from .docx or .txt, preserving original indices."""
    p = Path(path)
    if p.suffix.lower() == ".docx":
        doc = Document(str(p))
        texts: List[str] = []
        indices: List[int] = []
        for idx, para in enumerate(doc.paragraphs):
            if para.text.strip():
                texts.append(para.text)
                indices.append(idx)
        return texts, indices, True

    raw = p.read_text(encoding="utf-8")
    # Split on blank lines if present; otherwise line-by-line
    blocks = re.split(r"\n\s*\n", raw.strip()) if "\n\n" in raw else raw.splitlines()
    texts = [b.strip() for b in blocks if b.strip()]
    indices = list(range(len(texts)))
    return texts, indices, False


def audit_translation_docx(
    en_path: str | Path,
    zh_path: str | Path,
    *,
    glossary_path: Optional[str | Path] = None,
    strict_glossary: bool = False,
    annotate_out: Optional[str | Path] = None,
    author: str = "eng_deai_guard_translation",
) -> Dict[str, Any]:
    """Audit EN source (.docx/.txt) against ZH translation (.docx/.txt).

    When `annotate_out` is provided and `zh_path` is a `.docx`, attaches all
    paragraph-level errors, terminology warnings, and translationese findings as
    non-destructive native Word `<w:comment>` annotations with SHA-256 XML
    invariance verification.
    """
    en_paras, _, _ = _load_paragraphs_with_indices(en_path)
    zh_paras, zh_indices, zh_is_docx = _load_paragraphs_with_indices(zh_path)
    glossary = load_en_zh_glossary(glossary_path)

    result = audit_translation_pair(
        en_paras,
        zh_paras,
        glossary=glossary,
        strict_glossary=strict_glossary,
    )
    result["en_path"] = str(en_path)
    result["zh_path"] = str(zh_path)

    if annotate_out:
        if not zh_is_docx:
            raise ValueError("annotate_out requires zh_path to be a .docx file.")
        comments_map: Dict[int, List[str]] = {}
        # Attach global warnings/errors to the first non-empty ZH paragraph if available
        if zh_indices:
            first_idx = zh_indices[0]
            for ge in result["global_errors"]:
                comments_map.setdefault(first_idx, []).append(f"[ERROR/{ge['code']}] {ge['message']}")
            for gw in result["global_warnings"]:
                comments_map.setdefault(first_idx, []).append(f"[WARN/{gw['code']}] {gw['message']}")

        for pr in result["paragraphs"]:
            pair_i = pr["pair_index"]
            if pair_i >= len(zh_indices):
                continue
            docx_idx = zh_indices[pair_i]
            notes: List[str] = []
            for e in pr["errors"]:
                notes.append(f"[ERROR/{e['code']}] {e['message']}")
            for w in pr["warnings"]:
                notes.append(f"[WARN/{w['code']}] {w['message']}")
            if notes:
                comments_map.setdefault(docx_idx, []).extend(notes)

        ann_summary = attach_docx_comments(
            zh_path,
            annotate_out,
            comments_map,
            author=author,
        )
        result["annotated_docx"] = ann_summary

    return result
