"""Clean-room engineering zero-loss rewrite validator (Shielding -> Counter -> Style).

Designed for Chinese/English mechanical & process-equipment engineering theses
(e.g., BEM800-0.4/0.3-136-4.5/25-4I kerosene cooler graduation design).

Design principles (clean-room synthesis):
1. Shield structured engineering tokens (standards, equipment models, citations,
   pipe specs, steel grades, scientific notation, ranges, signed quantities+units,
   and 1-2 digit integers) BEFORE any style/punctuation scan, so GB/T em-dashes
   and temperature/pressure ranges never trigger false positives.
2. Never cast numbers to binary float; use exact normalized string Multisets
   (Counter) to avoid floating-point rounding drift.
3. Enforce academic exemptions so genuine engineering terms (e.g., 闭环, 校核,
   参数, 载荷, 式中：) are never misflagged as AI consulting buzzwords.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re
from typing import Dict, List, Literal, Tuple

Platform = Literal["cnki", "cqvip", "en_abstract"]

# Ordered shielding patterns (strictly longest / most specific first).
RE_STD_CODE = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:GB/T|GB|NB/T|HG/T|JB/T|SH/T|SY/T|TSG|ASME|TEMA|ISO|ASTM)\s*"
    r"\d+(?:\.\d+)?(?:\s*[~～\-–—]\s*\d+(?:\.\d+)?)?"
    r"(?:\s*[—–\-－]\s*(?:19|20)\d{2})?"
    r"(?![A-Za-z0-9])"
)

RE_SCHOOL_DOC_CODE = re.compile(r"长理工教字〔\d{4}〕\d+\s*号")

RE_MODEL_CODE = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:"
    r"[A-Z]{2,4}\d{2,4}(?:-\d+(?:\.\d+)?/\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?/\d+(?:\.\d+)?-\d+[A-Z]?)"
    r"|(?:EHA|DN|PN)\d+(?:[×xX]\d+(?:\.\d+)?)?"
    r")"
    r"(?![A-Za-z0-9])"
)

# Single, range, or grouped citations: [1], [1-3], [2–4], [4,5], [1, 3–5]
# Negative lookahead (?!\() prevents swallowing Markdown links [label](url).
RE_CITATION = re.compile(r"\[\s*\d+(?:\s*[-–—~,，、]\s*\d+)*\s*\](?!\()")

RE_PIPE_SPEC = re.compile(
    r"[φΦ∅]\s*\d+(?:\.\d+)?(?:\s*[×xX*]\s*\d+(?:\.\d+)?)?(?:\s*mm)?"
)

RE_MATERIAL_GRADE = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:\d{1,3}#|"
    r"Q\d{3}[A-Z]?|"
    r"\d{2}Mn[A-Z]?|"
    r"0Cr\d{2}Ni\d{1,2}(?:Ti|Mo\d?)?|"
    r"S\d{5}|"
    r"3(?:04|16)L?)"
    r"(?![A-Za-z0-9])"
)

RE_SCI_NOTATION = re.compile(
    r"(?:\d+(?:\.\d+)?\s*[×xX*]\s*)?10(?:\s*\^\s*\{?-?\d+\}?|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)"
)

_UNIT_GROUP = (
    r"W/\(m[²2][·.]K\)|kJ/\(kg[·.]K\)|kg/\(m[³3]\)|"
    r"m/s|kg/s|t/h|t/a|万元|kW|MW|MPa|kPa|Pa|mm|cm|m[²2³3]|"
    r"kg|℃|°C|K|%|h|块|根|程|层|台|套|组|排|列|件|篇"
)

RE_RANGE_QTY = re.compile(
    r"[±+\-−]?\d+(?:,\d{3})*(?:\.\d+)?\s*[~～\-–—]\s*"
    r"[±+\-−]?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:" + _UNIT_GROUP + r")"
)

RE_NUM_UNIT = re.compile(
    r"[±+\-−]?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:" + _UNIT_GROUP + r")"
    r"(?![A-Za-z])"
)

RE_BARE_NUM = re.compile(r"(?<![A-Za-z0-9_])[±+\-−]?\d+(?:,\d{3})*(?:\.\d+)?(?![A-Za-z0-9_])")

BOUNDARY_QUALIFIERS: Tuple[str, ...] = (
    "无需膨胀节",
    "不满足",
    "满足",
    "不超过",
    "不低于",
    "小于",
    "大于",
    "不得",
    "严禁",
    "≤",
    "≥",
    "≪",
    "±",
)

# Platform style lists (engineering-adapted with academic exemptions).
BANNED_CLICHES_ZH: Tuple[str, ...] = (
    "综上所述",
    "总而言之",
    "值得一提的是",
    "不可否认的是",
    "显而易见的是",
    "毋庸置疑",
    "赋能",
    "抓手",
    "痛点",
    "锚点",
    "生态位",
    "链路打通",
    "全景视角",
)

CQVIP_EXTRA_BANNED: Tuple[str, ...] = (
    "并非…而是",
    "不是…而是",
    "此外，",
    "研究者认为",
)

BANNED_EN_WORDS: Tuple[str, ...] = (
    "delve",
    "underscore",
    "underscores",
    "pivotal",
    "tapestry",
    "holistic",
    "foster",
    "leverage",
    "lopsided",
    "deadlock",
)

# Engineering terms explicitly exempted from generic AI buzzword flags.
ENGINEERING_EXEMPT_TERMS: Tuple[str, ...] = (
    "闭环",
    "参数",
    "载荷",
    "校核",
    "工况",
    "裕量",
    "折流板",
    "管程",
    "壳程",
)

RE_SUSPENSE_DASH_ZH = re.compile(r"——")
RE_UNSHIELDED_DASH_EN = re.compile(r"[—–]")
RE_PRONOUN_CLUSTER = re.compile(r"[其该它]")


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _norm_num_str(text: str) -> str:
    s = text.strip()
    s = s.replace(",", "")
    s = s.replace("°C", "℃")
    s = s.replace("−", "-")
    s = s.replace("～", "~").replace("–", "-").replace("—", "-")
    s = re.sub(r"\s+", "", s)
    return s


def _norm_std(text: str) -> str:
    s = re.sub(r"\s+", "", text.strip())
    s = s.replace("～", "~").replace("－", "—").replace("–", "—").replace("-", "—")
    # Preserve single space after prefix like GB/T if needed? Uniform strip is safer.
    return s


def _norm_citation(text: str) -> str:
    s = re.sub(r"\s+", "", text.strip())
    s = s.replace("–", "-").replace("—", "-").replace("～", "~").replace("，", ",").replace("、", ",")
    return s


@dataclass
class EntityInventory:
    """Structured engineering entities extracted from a text paragraph."""

    standards: Counter = field(default_factory=Counter)
    models: Counter = field(default_factory=Counter)
    citations: Counter = field(default_factory=Counter)
    pipe_specs: Counter = field(default_factory=Counter)
    materials: Counter = field(default_factory=Counter)
    sci_notations: Counter = field(default_factory=Counter)
    ranges: Counter = field(default_factory=Counter)
    quantities: Counter = field(default_factory=Counter)
    bare_numbers: Counter = field(default_factory=Counter)
    qualifiers: Counter = field(default_factory=Counter)
    shielded_text: str = ""

    def as_dict(self) -> Dict[str, Dict[str, int]]:
        return {
            "standards": dict(self.standards),
            "models": dict(self.models),
            "citations": dict(self.citations),
            "pipe_specs": dict(self.pipe_specs),
            "materials": dict(self.materials),
            "sci_notations": dict(self.sci_notations),
            "ranges": dict(self.ranges),
            "quantities": dict(self.quantities),
            "bare_numbers": dict(self.bare_numbers),
            "qualifiers": dict(self.qualifiers),
        }


def extract_entities(text: str) -> EntityInventory:
    """Extract and shield engineering entities in strict priority order."""
    inv = EntityInventory()
    work = text

    def _shield(pattern: re.Pattern, target: Counter, tag: str, normalizer) -> None:
        nonlocal work
        idx = 0

        def _repl(match: re.Match) -> str:
            nonlocal idx
            raw = match.group(0)
            target[normalizer(raw)] += 1
            token = f"⟦{tag}_{idx}⟧"
            idx += 1
            return token

        work = pattern.sub(_repl, work)

    _shield(RE_STD_CODE, inv.standards, "STD", _norm_std)
    _shield(RE_SCHOOL_DOC_CODE, inv.standards, "DOCSTD", _norm_ws)
    _shield(RE_MODEL_CODE, inv.models, "MDL", lambda s: re.sub(r"\s+", "", s))
    _shield(RE_CITATION, inv.citations, "CIT", _norm_citation)
    _shield(RE_PIPE_SPEC, inv.pipe_specs, "PIPE", _norm_num_str)
    _shield(RE_MATERIAL_GRADE, inv.materials, "MAT", lambda s: s.strip())
    _shield(RE_SCI_NOTATION, inv.sci_notations, "SCI", _norm_num_str)
    _shield(RE_RANGE_QTY, inv.ranges, "RNG", _norm_num_str)
    _shield(RE_NUM_UNIT, inv.quantities, "QTY", _norm_num_str)
    _shield(RE_BARE_NUM, inv.bare_numbers, "NUM", _norm_num_str)

    for q in BOUNDARY_QUALIFIERS:
        count = text.count(q)
        if count > 0:
            inv.qualifiers[q] = count

    inv.shielded_text = work
    return inv


@dataclass
class ValidationResult:
    """Result of validating a single rewritten paragraph against its original."""

    passed: bool
    platform: Platform
    hard_errors: List[str] = field(default_factory=list)
    style_warnings: List[str] = field(default_factory=list)
    original_entities: Dict[str, Dict[str, int]] = field(default_factory=dict)
    rewritten_entities: Dict[str, Dict[str, int]] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "passed": self.passed,
            "platform": self.platform,
            "hard_errors": self.hard_errors,
            "style_warnings": self.style_warnings,
            "original_entities": self.original_entities,
            "rewritten_entities": self.rewritten_entities,
        }


def _diff_counters(
    orig: Counter, got: Counter, label: str, errors: List[str], check_extra: bool = True
) -> None:
    missing = orig - got
    extra = got - orig
    if missing:
        items = ", ".join(f"{k} (x{v})" for k, v in sorted(missing.items()))
        errors.append(f"[{label}] 缺失或被篡改: {items}")
    if check_extra and extra:
        items = ", ".join(f"{k} (x{v})" for k, v in sorted(extra.items()))
        errors.append(f"[{label}] 疑似凭空新增或错配: {items}")


def validate_pair(
    original: str,
    rewritten: str,
    platform: Platform = "cnki",
    strict_style: bool = False,
    min_length: int = 20,
) -> ValidationResult:
    """Validate one rewritten engineering paragraph against its original.

    Hard errors ALWAYS fail validation (exit 1).
    Style warnings fail validation only when strict_style=True.
    """
    hard_errors: List[str] = []
    style_warnings: List[str] = []

    rew_stripped = rewritten.strip()
    if len(rew_stripped) < min_length:
        hard_errors.append(f"[长度] 改写后过短（{len(rew_stripped)} < {min_length} 字）")

    orig_inv = extract_entities(original)
    rew_inv = extract_entities(rewritten)

    # Layer 2: Zero-loss engineering entity checks.
    _diff_counters(orig_inv.standards, rew_inv.standards, "国标/规范号", hard_errors)
    _diff_counters(orig_inv.models, rew_inv.models, "设备型号", hard_errors)
    _diff_counters(orig_inv.citations, rew_inv.citations, "引文上标", hard_errors)
    _diff_counters(orig_inv.pipe_specs, rew_inv.pipe_specs, "管径规格", hard_errors)
    _diff_counters(orig_inv.materials, rew_inv.materials, "材料牌号", hard_errors)
    _diff_counters(orig_inv.sci_notations, rew_inv.sci_notations, "科学计数法", hard_errors)
    _diff_counters(orig_inv.ranges, rew_inv.ranges, "数值区间", hard_errors)
    _diff_counters(orig_inv.quantities, rew_inv.quantities, "物理量+单位", hard_errors)
    _diff_counters(orig_inv.bare_numbers, rew_inv.bare_numbers, "工程数值(含1-2位整数)", hard_errors)

    # Boundary qualifiers: check missing polarity/negation markers (e.g., 无需膨胀节, 不满足).
    _diff_counters(
        orig_inv.qualifiers,
        rew_inv.qualifiers,
        "边界限定词",
        hard_errors,
        check_extra=False,
    )

    # Layer 3: Post-mask platform style checks (only on shielded prose!).
    prose = rew_inv.shielded_text

    if platform in ("cnki", "cqvip"):
        for cliche in BANNED_CLICHES_ZH:
            if cliche in prose and cliche not in orig_inv.shielded_text:
                style_warnings.append(f"[套话] 出现高频 AI 套话/黑话: {cliche}")
        if RE_SUSPENSE_DASH_ZH.search(prose):
            style_warnings.append("[标点] 散文中出现连续破折号 '——'（已豁免国标与区间）")

        if platform == "cqvip":
            if "？" in prose or "?" in prose:
                style_warnings.append("[维普] 出现问号（维普实测设问句通关率极低）")
            # Exempt formula symbol explanation lead-in ("式中：" / "其中：")
            prose_no_formula_colon = re.sub(r"(?:式中|其中)：", "", prose)
            if "：" in prose_no_formula_colon or "；" in prose_no_formula_colon:
                style_warnings.append("[维普] 非公式说明处出现冒号或分号，建议拆成短陈述句")
            for extra in CQVIP_EXTRA_BANNED:
                if extra in prose:
                    style_warnings.append(f"[维普] 命中高风险模板词: {extra}")

        elif platform == "cnki":
            # Split by sentence terminator to check ultra-long grapevine sentences.
            for sent in re.split(r"[。！？]", prose):
                s = sent.strip()
                if not s:
                    continue
                if len(s) > 170 or s.count("，") >= 7:
                    style_warnings.append(
                        f"[知网] 单句过长（{len(s)} 字 / {s.count('，')} 个逗号），建议拆分为 2-3 个短分句"
                    )
            if len(RE_PRONOUN_CLUSTER.findall(prose)) >= 5:
                style_warnings.append("[知网] 代词 '其/该/它' 出现 >= 5 次，建议改用具体工程主语")

    elif platform == "en_abstract":
        if RE_UNSHIELDED_DASH_EN.search(prose):
            style_warnings.append("[英文摘要] 散文中出现未豁免的 em/en-dash（国标与数值区间已自动放行）")
        lower_prose = prose.lower()
        for word in BANNED_EN_WORDS:
            if re.search(rf"\b{re.escape(word)}\b", lower_prose):
                style_warnings.append(f"[英文摘要] 命中高频 LLM 词汇: {word}")

    passed = len(hard_errors) == 0 and (not strict_style or len(style_warnings) == 0)
    return ValidationResult(
        passed=passed,
        platform=platform,
        hard_errors=hard_errors,
        style_warnings=style_warnings,
        original_entities=orig_inv.as_dict(),
        rewritten_entities=rew_inv.as_dict(),
    )


def validate_clones(
    original: str,
    variants: List[str],
    platform: Platform = "cnki",
    max_pair_sim: float = 0.78,
    strict_style: bool = False,
) -> Dict:
    """Validate a batch of shadow-clone variants for fidelity + pairwise diversity."""
    results = [
        validate_pair(original, v, platform=platform, strict_style=strict_style)
        for v in variants
    ]
    similarity_violations: List[Dict] = []
    for i in range(len(variants)):
        for j in range(i + 1, len(variants)):
            ratio = SequenceMatcher(None, variants[i], variants[j]).ratio()
            if ratio >= max_pair_sim:
                similarity_violations.append(
                    {
                        "pair": [i + 1, j + 1],
                        "similarity": round(ratio, 4),
                        "threshold": max_pair_sim,
                    }
                )

    all_valid = all(r.passed for r in results) and len(similarity_violations) == 0
    return {
        "passed": all_valid,
        "platform": platform,
        "variant_count": len(variants),
        "variant_results": [r.to_dict() for r in results],
        "similarity_violations": similarity_violations,
    }
