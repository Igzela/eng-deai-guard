"""Clean-room bilingual (ZH<->EN) terminology lock, numerical/standard parity,
and academic English abstract structural de-AI linter.

Clean-room design principles inspired by permissive MIT open-source references:
- Order-sensitive masking + fullwidth normalization + one-way ZH->EN glossary lock
  & CJK residue / length-ratio gates (inspired by GongfaChen/back-translate-refinement, MIT).
- Academic English structural de-AI linting (superficial trailing -ing clauses,
  copula avoidance, object negation, exposition tropes, Kobak excess "style" words,
  <100-word abstain gate & ESL fairness notice) inspired by jman4162/slopscore (MIT),
  tae898/de-llm (MIT), and berenslab/llm-excess-vocab (MIT).

Zero third-party runtime dependencies beyond python-docx (already in requirements.txt).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from docx import Document

# ---------------------------------------------------------------------------
# 1. Normalization & Order-Sensitive Shielding (Standards -> Models -> Cites -> Sci/Nums)
# ---------------------------------------------------------------------------

FULLWIDTH_TRANS = str.maketrans(
    "０１２３４５６７８９．％＋－，（）［］：；",
    "0123456789.%+-,()[]:;",
)

# Normalize en/em dashes and minus variants inside standards/numbers
DASH_NORM_RE = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2212]")

# Engineering standards (GB/T, NB/T, HG/T, TSG, ASME, TEMA, ISO, ASTM)
STANDARD_RE = re.compile(
    r"(?:"
    r"(?:GB/T|GB|NB/T|HG/T|JB/T|SH/T|ISO|ASTM)\s*\d+(?:\.\d+)?(?:[~～\-—–]\d+(?:\.\d+)?)?(?:[—–\-]\d{4})?"
    r"|TSG\s*\d+(?:[—–\-]\d{4})?"
    r"|ASME\s+BPVC(?:\s+Sec\.?\s*[IVX]+(?:\s+Div\.?\s*\d+)?)?"
    r"|TEMA(?:\s+Class\s+[RCB])?"
    r")",
    re.IGNORECASE,
)

# Heat exchanger / pressure vessel model codes (e.g. BEM800-0.4/0.3-136-4.5/25-4I, EHA800×10)
MODEL_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:[A-Z]{2,4}\d{3,4}-\d+(?:\.\d+)?/\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?/\d+(?:\.\d+)?-\d+[A-Z]?"
    r"|EHA\d+[×xX]\d+(?:\.\d+)?)(?![A-Za-z0-9_])"
)

# Bracketed numeric citations: [1], [1-3], [4,5], [1, 2-4]
CITATION_RE = re.compile(r"\[\s*\d+(?:\s*[-–—,，]\s*\d+)*\s*\]")

# Material grades that contain digits (Q345R, 20#, 16MnII, 304L, 316L)
MATERIAL_RE = re.compile(r"(?<![A-Za-z0-9_])(?:Q\d{3}[A-Z]?|20#|16Mn(?:R|II|III)?|(?:304|316)L?)(?![A-Za-z0-9_])")

# Scientific notation: 1.2×10^4, 1.2x10^4, 1.2e4, 1.2E-4, 10^-4
SCI_NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_.])"
    r"(?:([-+]?\d+(?:\.\d+)?)\s*[×xX*]\s*10\s*\^?\s*([-+]?\d+)"
    r"|([-+]?\d+(?:\.\d+)?)[eE]([-+]?\d+))"
    r"(?![A-Za-z0-9_])"
)

# General numbers (including thousands separators like 1,541.66 and trailing %; handles φ25)
NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_.])"
    r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?)"
    r"(?![A-Za-z0-9_])"
)

# Key physical unit tokens (normalized canonical keys)
UNIT_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("W/(m2·K)", re.compile(r"W\s*/\s*\(\s*m[²2]\s*[·⋅*]?\s*K\s*\)|W\s*m-2\s*K-1", re.IGNORECASE)),
    ("kW", re.compile(r"(?<![A-Za-z])kW(?![A-Za-z])")),
    ("MW", re.compile(r"(?<![A-Za-z])MW(?![A-Za-z])")),
    ("MPa", re.compile(r"(?<![A-Za-z])MPa(?![A-Za-z])")),
    ("kPa", re.compile(r"(?<![A-Za-z])kPa(?![A-Za-z])")),
    ("Pa", re.compile(r"(?<![A-Za-z])Pa(?![A-Za-z])")),
    ("m2", re.compile(r"(?<![A-Za-z])m[²2](?![A-Za-z0-9])")),
    ("mm", re.compile(r"(?<![A-Za-z])mm(?![A-Za-z])")),
    ("kg/s", re.compile(r"\bkg/s\b|\bkg\s*s-1\b")),
    ("kg/h", re.compile(r"\bkg/h\b|\bkg\s*h-1\b")),
    ("kg", re.compile(r"(?<![A-Za-z])kg(?![A-Za-z])(?!/[sh])")),
    ("degC", re.compile(r"℃|°\s*C\b")),
    ("t/a", re.compile(r"\bt/a\b|吨/年|t/yr\b", re.IGNORECASE)),
)

CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
EN_WORD_RE = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")
EN_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")

# Spelled-out small English integers that correspond to Arabic digits in ZH drafts
EN_NUMBER_WORDS: Dict[str, str] = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "twelve": "12",
    "twenty-four": "24",
}

# ---------------------------------------------------------------------------
# 2. Built-in Heat Exchanger / Process Equipment Bilingual Glossary (Extensible)
# ---------------------------------------------------------------------------

DEFAULT_HEAT_EXCHANGER_GLOSSARY: Dict[str, List[str]] = {
    "管壳式换热器": ["shell-and-tube heat exchanger", "shell and tube heat exchanger", "sthe"],
    "固定管板式换热器": ["fixed tubesheet heat exchanger", "fixed tube-sheet heat exchanger", "fixed tube sheet heat exchanger"],
    "煤油冷却器": ["kerosene cooler"],
    "折流板": ["baffle", "baffles", "segmental baffle", "segmental baffles"],
    "弓形折流板": ["segmental baffle", "segmental baffles"],
    "管程": ["tube pass", "tube passes", "tube-side", "tube side"],
    "壳程": ["shell side", "shell-side", "shell pass"],
    "换热管": ["heat exchange tube", "heat exchange tubes", "heat transfer tube", "heat transfer tubes", "tubes"],
    "管板": ["tubesheet", "tube sheet"],
    "膨胀节": ["expansion joint", "expansion joints"],
    "椭圆封头": ["ellipsoidal head", "elliptical head"],
    "总传热系数": ["overall heat transfer coefficient"],
    "传热面积": ["heat transfer area", "heat exchange area"],
    "面积裕度": ["area margin", "surface area margin", "excess area", "overdesign"],
    "污垢热阻": ["fouling resistance", "fouling factor"],
    "压降": ["pressure drop"],
    "热负荷": ["heat load", "heat duty", "thermal load", "thermal duty"],
    "壳体": ["shell", "shell cylinder"],
    "鞍式支座": ["saddle support", "saddle supports"],
    "防冲板": ["impingement plate", "impingement baffle"],
    "拉杆": ["tie rod", "tie rods"],
    "定距管": ["spacer", "spacers", "spacer tube"],
    "壁温差": ["wall temperature difference", "metal temperature difference"],
    "强度校核": ["strength check", "strength calculation", "strength verification"],
    "热力计算": ["thermal calculation", "thermal design"],
    "水压试验": ["hydrostatic test", "hydraulic test"],
}

# ---------------------------------------------------------------------------
# 3. Academic English Structural De-AI Rules (MIT clean-room synthesis)
# ---------------------------------------------------------------------------

# Structural patterns weighted higher than stale lexical buzzwords (tae898/de-llm & slopscore)
STRUCTURAL_PATTERNS: Tuple[Tuple[str, str, float, re.Pattern[str]], ...] = (
    (
        "SUPERFICIAL_ING_CLAUSE",
        "Trailing participial -ing commentary clause (e.g., ', thereby enhancing...')",
        3.0,
        re.compile(
            r",\s*(?:thereby|thus|hence|ultimately)?\s*"
            r"(?:highlighting|underscoring|emphasizing|demonstrating|showcasing|ensuring|"
            r"enhancing|fostering|facilitating|paving|enabling|reflecting|indicating)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "COPULA_AVOIDANCE",
        "Inflated copula replacement ('serves as a', 'stands as a', 'acts as a crucial')",
        2.5,
        re.compile(
            r"\b(?:serves|stands|functions|acts)\s+as\s+(?:a|an)\s+"
            r"(?:crucial|vital|pivotal|key|essential|cornerstone|testament|bridge|catalyst|beacon)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "EXPOSITION_TROPE",
        "Formulaic exposition trope ('not merely X, but Y', 'plays a pivotal role', 'in the realm of')",
        2.5,
        re.compile(
            r"\b(?:"
            r"not\s+(?:merely|only|just)\b[^.!?]{3,60}\bbut\s+(?:also\s+)?(?:a\s+)?(?:vital|crucial|fundamental|broader|deeper)"
            r"|plays?\s+a\s+(?:crucial|pivotal|vital|paramount|indispensable)\s+role"
            r"|in\s+the\s+(?:realm|landscape|era|tapestry)\s+of"
            r"|a\s+(?:comprehensive|holistic|nuanced|multifaceted)\s+(?:understanding|overview|framework|exploration)"
            r"|paves?\s+the\s+way\s+for"
            r"|it\s+is\s+worth\s+noting\s+that"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "OBJECT_NEGATION_RHETORIC",
        "Rhetorical object negation ('adds no value', 'leaves no doubt', 'poses no challenge')",
        2.0,
        re.compile(
            r"\b(?:adds|leaves|changes|offers|brings|yields)\s+no\s+"
            r"(?:doubt|question|overhead|latency|value|benefit|ambiguity|surprise)\b",
            re.IGNORECASE,
        ),
    ),
)

# Kobak et al. (2025, Science Advances) excess "style" words ONLY (content/domain nouns excluded)
EXCESS_STYLE_WORDS: Tuple[str, ...] = (
    "delve", "delves", "delving",
    "underscore", "underscores", "underscoring",
    "showcase", "showcases", "showcasing",
    "pivotal", "paramount", "meticulous", "meticulously",
    "intricate", "intricacies", "tapestry", "multifaceted",
    "holistic", "synergistic", "unprecedented", "groundbreaking",
    "realm", "boasts", "leveraging", "fostering",
    "accentuate", "accentuates", "commendable", "noteworthy",
    "furthermore", "moreover", "additionally",
)

EXCESS_STYLE_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in EXCESS_STYLE_WORDS) + r")\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# 4. Data Structures & Helpers
# ---------------------------------------------------------------------------

def normalize_text_for_parity(text: str) -> str:
    """Normalize fullwidth digits/punctuation and Unicode dashes."""
    out = text.translate(FULLWIDTH_TRANS)
    out = DASH_NORM_RE.sub("-", out)
    return out


def _canonical_standard(raw: str) -> str:
    s = normalize_text_for_parity(raw).upper()
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace("～", "~")
    s = re.sub(r"\s*-\s*", "-", s)
    return s


def _canonical_number(raw: str) -> str:
    """Normalize numbers: strip thousands commas, normalize trailing zeros where safe."""
    s = normalize_text_for_parity(raw).strip()
    is_pct = s.endswith("%")
    core = s[:-1] if is_pct else s
    core = core.replace(",", "").lstrip("+")
    try:
        d = Decimal(core)
        # Keep canonical decimal representation without trailing useless zeros for parity
        norm = format(d.normalize(), "f")
        if "." in norm:
            norm = norm.rstrip("0").rstrip(".")
        if norm == "-0":
            norm = "0"
    except InvalidOperation:
        norm = core
    return f"{norm}%" if is_pct else norm


def _canonical_sci(mantissa: str, exp: str) -> str:
    try:
        d = Decimal(mantissa.lstrip("+")) * (Decimal(10) ** int(exp))
        norm = format(d.normalize(), "f")
        if "." in norm:
            norm = norm.rstrip("0").rstrip(".")
        return norm
    except (InvalidOperation, ValueError):
        return f"{mantissa}e{exp}"


@dataclass
class BilingualEntities:
    standards: Counter = field(default_factory=Counter)
    models: Counter = field(default_factory=Counter)
    materials: Counter = field(default_factory=Counter)
    citations: Counter = field(default_factory=Counter)
    numbers: Counter = field(default_factory=Counter)
    units: Counter = field(default_factory=Counter)

    def to_dict(self) -> Dict[str, Dict[str, int]]:
        return {
            "standards": dict(self.standards),
            "models": dict(self.models),
            "materials": dict(self.materials),
            "citations": dict(self.citations),
            "numbers": dict(self.numbers),
            "units": dict(self.units),
        }


def extract_bilingual_entities(text: str) -> BilingualEntities:
    """Order-sensitive masking extractor so digits inside standards/models/citations
    do not pollute numerical parity checks."""
    norm = normalize_text_for_parity(text)
    inv = BilingualEntities()
    masked = norm

    # 1. Units (extracted before masking, since units may sit next to numbers/models)
    for unit_key, pat in UNIT_PATTERNS:
        hits = pat.findall(norm)
        if hits:
            inv.units[unit_key] += len(hits)

    # 2. Standards
    def _mask_std(m: re.Match[str]) -> str:
        inv.standards[_canonical_standard(m.group(0))] += 1
        return " " * len(m.group(0))

    masked = STANDARD_RE.sub(_mask_std, masked)

    # 3. Equipment Models
    def _mask_model(m: re.Match[str]) -> str:
        inv.models[m.group(0).upper().replace("X", "×")] += 1
        return " " * len(m.group(0))

    masked = MODEL_RE.sub(_mask_model, masked)

    # 4. Material grades (Q345R, 20#, 304L)
    def _mask_mat(m: re.Match[str]) -> str:
        inv.materials[m.group(0).upper()] += 1
        return " " * len(m.group(0))

    masked = MATERIAL_RE.sub(_mask_mat, masked)

    # 5. Citations
    def _mask_cite(m: re.Match[str]) -> str:
        token = re.sub(r"\s+", "", m.group(0))
        inv.citations[token] += 1
        return " " * len(m.group(0))

    masked = CITATION_RE.sub(_mask_cite, masked)

    # 6. Scientific notation
    def _mask_sci(m: re.Match[str]) -> str:
        if m.group(1) is not None:
            inv.numbers[_canonical_sci(m.group(1), m.group(2))] += 1
        else:
            inv.numbers[_canonical_sci(m.group(3), m.group(4))] += 1
        return " " * len(m.group(0))

    masked = SCI_NUM_RE.sub(_mask_sci, masked)

    # 7. Remaining numbers (including φ25, 1,541.66, 24, 4, +28.46%)
    for m in NUM_RE.finditer(masked):
        inv.numbers[_canonical_number(m.group(1))] += 1

    return inv


def load_glossary(glossary_path: Optional[str | Path] = None) -> Dict[str, List[str]]:
    """Return built-in heat-exchanger glossary merged with optional JSON override."""
    merged: Dict[str, List[str]] = {
        k: list(v) for k, v in DEFAULT_HEAT_EXCHANGER_GLOSSARY.items()
    }
    if glossary_path:
        raw = json.loads(Path(glossary_path).read_text(encoding="utf-8"))
        for zh_term, en_vals in raw.items():
            if isinstance(en_vals, str):
                variants = [x.strip() for x in re.split(r"[;/]", en_vals) if x.strip()]
            else:
                variants = [str(x).strip() for x in en_vals if str(x).strip()]
            if variants:
                merged[str(zh_term).strip()] = variants
    return merged


# ---------------------------------------------------------------------------
# 5. Bilingual ZH <-> EN Audit
# ---------------------------------------------------------------------------

def audit_bilingual_pair(
    zh_text: str,
    en_text: str,
    *,
    glossary: Optional[Mapping[str, Sequence[str]]] = None,
    strict_glossary: bool = False,
    length_ratio_band: Tuple[float, float] = (0.45, 0.95),
) -> Dict[str, Any]:
    """Audit ZH source vs EN target (abstract or foreign-paper translation).

    Checks:
      1. Hard entity parity (standards, models, materials, citations, normalized numbers, units)
         with spelled-out small English integer awareness (e.g., 'four' <-> '4').
      2. One-way ZH -> EN glossary lock (never enforces EN -> ZH to avoid pronoun FPs).
      3. Leftover CJK residue in EN target (>= 2 Han chars -> ERROR).
      4. EN words / ZH Han chars ratio band (WARNING when out of range).
    """
    active_glossary = glossary if glossary is not None else DEFAULT_HEAT_EXCHANGER_GLOSSARY
    zh_ent = extract_bilingual_entities(zh_text)
    en_ent = extract_bilingual_entities(en_text)

    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    # Account for spelled-out small English integers in EN text before flagging missing numbers
    en_lower = en_text.lower()
    en_word_number_hits: Counter = Counter()
    for word, digit in EN_NUMBER_WORDS.items():
        hits = re.findall(rf"\b{re.escape(word)}\b", en_lower)
        if hits:
            en_word_number_hits[digit] += len(hits)

    # 1. Hard parity checks
    for field_name in ("standards", "models", "materials", "citations"):
        zh_c: Counter = getattr(zh_ent, field_name)
        en_c: Counter = getattr(en_ent, field_name)
        missing = zh_c - en_c
        extra = en_c - zh_c
        if missing:
            errors.append({
                "code": f"MISSING_{field_name.upper()}_IN_EN",
                "severity": "ERROR",
                "items": dict(missing),
                "message": f"Missing {field_name} in English text: {dict(missing)}",
            })
        if extra:
            errors.append({
                "code": f"EXTRA_{field_name.upper()}_IN_EN",
                "severity": "ERROR",
                "items": dict(extra),
                "message": f"Unexpected extra {field_name} in English text: {dict(extra)}",
            })

    # Numbers parity (allow spelled-out small integers in EN to satisfy ZH Arabic digits)
    en_nums_effective = Counter(en_ent.numbers)
    for digit, count in en_word_number_hits.items():
        if zh_ent.numbers.get(digit, 0) > en_nums_effective.get(digit, 0):
            en_nums_effective[digit] += min(
                count, zh_ent.numbers[digit] - en_nums_effective[digit]
            )
    missing_nums = zh_ent.numbers - en_nums_effective
    extra_nums = en_ent.numbers - zh_ent.numbers
    if missing_nums:
        errors.append({
            "code": "MISSING_NUMBERS_IN_EN",
            "severity": "ERROR",
            "items": dict(missing_nums),
            "message": f"Numerical drift: missing in EN {dict(missing_nums)}",
        })
    if extra_nums:
        errors.append({
            "code": "EXTRA_NUMBERS_IN_EN",
            "severity": "ERROR",
            "items": dict(extra_nums),
            "message": f"Numerical drift: extra/altered in EN {dict(extra_nums)}",
        })

    # Units parity (missing unit in EN is ERROR; extra unit is WARNING since EN prose may spell out)
    missing_units = zh_ent.units - en_ent.units
    if missing_units:
        errors.append({
            "code": "MISSING_UNITS_IN_EN",
            "severity": "ERROR",
            "items": dict(missing_units),
            "message": f"Physical units missing in EN: {dict(missing_units)}",
        })

    # 2. One-way ZH -> EN glossary lock
    glossary_hits: List[Dict[str, Any]] = []
    glossary_misses: List[Dict[str, Any]] = []
    for zh_term, en_variants in active_glossary.items():
        if zh_term in zh_text:
            matched_variant = None
            for variant in en_variants:
                if re.search(rf"(?<![a-z]){re.escape(variant.lower())}(?:e?s)?(?![a-z])", en_lower):
                    matched_variant = variant
                    break
            if matched_variant:
                glossary_hits.append({"zh": zh_term, "matched_en": matched_variant})
            else:
                entry = {
                    "code": "GLOSSARY_TERM_DRIFT",
                    "severity": "ERROR" if strict_glossary else "WARNING",
                    "zh": zh_term,
                    "expected_en": list(en_variants),
                    "message": f"ZH term '{zh_term}' present without approved EN equivalent {list(en_variants)}",
                }
                glossary_misses.append(entry)
                if strict_glossary:
                    errors.append(entry)
                else:
                    warnings.append(entry)

    # 3. Leftover CJK residue in EN target
    cjk_runs = CJK_RUN_RE.findall(en_text)
    cjk_residue_chars = sum(len(r) for r in cjk_runs)
    if cjk_residue_chars >= 2:
        errors.append({
            "code": "CJK_RESIDUE_IN_EN",
            "severity": "ERROR",
            "runs": cjk_runs,
            "char_count": cjk_residue_chars,
            "message": f"Untranslated CJK residue ({cjk_residue_chars} chars) in EN text: {cjk_runs}",
        })

    # 4. EN words / ZH Han chars ratio band
    zh_han_count = sum(len(r) for r in CJK_RUN_RE.findall(zh_text))
    en_word_count = len(EN_WORD_RE.findall(en_text))
    length_ratio = round(en_word_count / zh_han_count, 3) if zh_han_count > 0 else 0.0
    if zh_han_count >= 15 and not (length_ratio_band[0] <= length_ratio <= length_ratio_band[1]):
        warnings.append({
            "code": "LENGTH_RATIO_OUT_OF_BAND",
            "severity": "WARNING",
            "ratio": length_ratio,
            "band": list(length_ratio_band),
            "message": (
                f"EN/ZH length ratio {length_ratio} outside typical engineering band "
                f"{length_ratio_band} (ZH={zh_han_count} Han chars, EN={en_word_count} words)"
            ),
        })

    return {
        "passed": len(errors) == 0,
        "summary": {
            "error_count": len(errors),
            "warning_count": len(warnings),
            "zh_han_chars": zh_han_count,
            "en_words": en_word_count,
            "en_zh_ratio": length_ratio,
            "glossary_matched": len(glossary_hits),
            "glossary_missed": len(glossary_misses),
        },
        "errors": errors,
        "warnings": warnings,
        "glossary_hits": glossary_hits,
        "zh_entities": zh_ent.to_dict(),
        "en_entities": en_ent.to_dict(),
    }


def extract_abstracts_from_docx(docx_path: str | Path) -> Tuple[str, str]:
    """Heuristically extract Chinese abstract ('摘要') and English abstract ('Abstract') from a .docx."""
    doc = Document(str(docx_path))
    zh_lines: List[str] = []
    en_lines: List[str] = []
    mode: Optional[str] = None

    zh_start = re.compile(r"^摘\s*要[:：]?$")
    en_start = re.compile(r"^abstract[:：]?$", re.IGNORECASE)
    stop_re = re.compile(r"^(?:关键词|关键字|keywords?|目\s*录|1\s+绪论|第\s*1\s*章|chapter\s*1)\b", re.IGNORECASE)

    for p in doc.paragraphs:
        txt = p.text.strip()
        if not txt:
            continue
        if zh_start.match(txt):
            mode = "zh"
            continue
        if en_start.match(txt):
            mode = "en"
            continue
        if stop_re.match(txt):
            mode = None
            continue
        if mode == "zh":
            zh_lines.append(txt)
        elif mode == "en":
            en_lines.append(txt)

    return "\n".join(zh_lines), "\n".join(en_lines)


# ---------------------------------------------------------------------------
# 6. Academic English Abstract Structural De-AI Linter
# ---------------------------------------------------------------------------

def lint_en_abstract(
    en_text: str,
    *,
    min_words: int = 100,
    gate_score: float = 25.0,
) -> Dict[str, Any]:
    """Lint an academic English abstract for 2025-2026 structural LLM tells & excess style words.

    Follows slopscore / de-llm calibrated honesty principles:
    - Abstains on texts < min_words (default 100) to prevent short-text false positives.
    - Weights structural patterns (-ing trailing clauses, copula avoidance, exposition tropes,
      rhetorical object negation) higher than stale lexical buzzwords.
    - Strictly uses Kobak 'style' words (never penalizes engineering domain content nouns).
    - Framed as formulaic-prose linting (Layer 1), NOT authorship proof.
    """
    words = EN_WORD_RE.findall(en_text)
    word_count = len(words)

    if word_count < min_words:
        return {
            "status": "ABSTAIN_TOO_SHORT",
            "passed": True,
            "word_count": word_count,
            "min_words": min_words,
            "slop_score": 0.0,
            "gate_score": gate_score,
            "findings": [],
            "disclaimer": (
                f"Text has {word_count} words (< {min_words} threshold); abstaining to avoid "
                "short-text false positives. Formulaic-prose linter only, not authorship proof."
            ),
        }

    findings: List[Dict[str, Any]] = []
    raw_points = 0.0

    # 1. Structural patterns
    for code, desc, weight, pat in STRUCTURAL_PATTERNS:
        for m in pat.finditer(en_text):
            raw_points += weight
            findings.append({
                "code": code,
                "category": "structural",
                "weight": weight,
                "match": m.group(0),
                "description": desc,
            })

    # 2. Excess style words (Kobak style-only subset)
    style_hits = Counter(m.group(1).lower() for m in EXCESS_STYLE_RE.finditer(en_text))
    for word, cnt in style_hits.items():
        pts = 1.5 * cnt
        raw_points += pts
        findings.append({
            "code": "EXCESS_STYLE_WORD",
            "category": "lexical_style",
            "weight": pts,
            "match": word,
            "count": cnt,
            "description": "High-excess LLM style word (Kobak et al. style subset); prefer plain engineering verbs/adjectives.",
        })

    # 3. Sentence length burstiness (CV)
    sents = [s.strip() for s in EN_SENT_SPLIT_RE.split(en_text) if len(EN_WORD_RE.findall(s)) >= 4]
    sent_lens = [len(EN_WORD_RE.findall(s)) for s in sents]
    sent_cv: Optional[float] = None
    if len(sent_lens) >= 4:
        mean_len = sum(sent_lens) / len(sent_lens)
        var = sum((x - mean_len) ** 2 for x in sent_lens) / len(sent_lens)
        sent_cv = round((var ** 0.5) / mean_len, 3) if mean_len > 0 else 0.0
        if sent_cv < 0.25:
            raw_points += 2.0
            findings.append({
                "code": "LOW_SENTENCE_BURSTINESS",
                "category": "rhythm",
                "weight": 2.0,
                "match": f"CV={sent_cv}",
                "description": "Uniform English sentence lengths (CV < 0.25); vary short factual result sentences with longer method sentences.",
            })

    # Normalize score per 250 words (typical thesis abstract length)
    normalized_score = round((raw_points / word_count) * 250.0, 2)
    passed = normalized_score < gate_score

    return {
        "status": "PASS" if passed else "FLAGGED_FORMULAIC_PROSE",
        "passed": passed,
        "word_count": word_count,
        "sentence_count": len(sent_lens),
        "sentence_length_cv": sent_cv,
        "slop_score": normalized_score,
        "gate_score": gate_score,
        "findings": findings,
        "disclaimer": (
            "Layer-1 formulaic English prose linter (ESL-fairness aware). "
            "High scores indicate repairable LLM phrasing patterns, NOT proof of authorship."
        ),
    }
