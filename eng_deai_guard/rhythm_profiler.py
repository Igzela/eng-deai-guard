"""Zero-GPU cross-paragraph rhythm profiler (300-550 char sliding window),
UTF-8 zlib compression-ratio & symmetric NCD boundary-drift detector, and
zero-width/invisible character hygiene scanner.

Clean-room statistical proxy synthesized from permissive MIT open-source references:
- Sentence-length CV, MATTR & opening-collision heuristics (tbhb/vale-ai-tells, MIT;
  k1y0miiii/ru-ai-text-detector, MIT).
- UTF-8 zlib compression-ratio repetition proxy (thinkst/zippy, MIT).
- Symmetric Normalized Compression Distance (NCD) for adjacent-window structural
  redundancy & style-boundary drift (hara-seihun/alpha-normalised-ncd, MIT).
- Zero-width / invisible character hygiene audit (swaylq/humanize-chinese, MIT).

IMPORTANT: These metrics are strictly zero-GPU local proxy hints for identifying
monotone/templated prose windows, style cliffs, and invisible-char contamination
before official CNKI/CQVIP canary testing. They are NOT commercial detector scores.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import math
import re
from typing import Dict, List, Sequence
import zlib

RE_SENT_SPLIT = re.compile(r"[。！？!?]+")
RE_TOKEN_ZH_EN = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{1,2}")
RE_OUTLINE_HINT = re.compile(r"本文(?:共分|主要结构|章节安排)|第[一二三四五六七]章(?:主要|介绍|论述)")

INVISIBLE_CHAR_NAMES: Dict[str, str] = {
    "\u200b": "U+200B(ZWSP)",
    "\u200c": "U+200C(ZWNJ)",
    "\u200d": "U+200D(ZWJ)",
    "\u2060": "U+2060(WJ)",
    "\ufeff": "U+FEFF(BOM/ZWNBSP)",
    "\u00ad": "U+00AD(SHY)",
    "\u200e": "U+200E(LRM)",
    "\u200f": "U+200F(RLM)",
}
RE_INVISIBLE_CHARS = re.compile("[" + "".join(re.escape(c) for c in INVISIBLE_CHAR_NAMES) + "]")


def _mean(vals: Sequence[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _std_pop(vals: Sequence[float]) -> float:
    if not vals:
        return 0.0
    m = _mean(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))


def sentence_length_cv(text: str, min_sentences: int = 4) -> float | None:
    """Compute population coefficient of variation (std/mean) of sentence lengths."""
    sents = [s.strip() for s in RE_SENT_SPLIT.split(text) if len(s.strip()) >= 6]
    if len(sents) < min_sentences:
        return None
    lengths = [float(len(s)) for s in sents]
    m = _mean(lengths)
    if m <= 0:
        return None
    return _std_pop(lengths) / m


def compute_mattr(text: str, window: int = 40) -> float:
    """Compute Moving-Average Type-Token Ratio (removes raw TTR length bias)."""
    tokens = RE_TOKEN_ZH_EN.findall(text.lower())
    n = len(tokens)
    if n == 0:
        return 0.0
    if n <= window:
        return len(set(tokens)) / n
    ratios = [
        len(set(tokens[i : i + window])) / window for i in range(n - window + 1)
    ]
    return _mean(ratios)


def compute_zlib_ratio_utf8(text: str) -> float:
    """Compute UTF-8 zlib (level=9) compressed-to-raw byte ratio.

    Lower ratios indicate higher structural/lexical repetition (templated AI prose).
    """
    raw = text.strip().encode("utf-8")
    if not raw:
        return 1.0
    return len(zlib.compress(raw, level=9)) / len(raw)


def symmetric_ncd(text_a: str, text_b: str) -> float:
    """Compute symmetric Normalized Compression Distance using zlib level=9.

    NCD(x, y) = (min(C(x+y), C(y+x)) - min(C(x), C(y))) / max(C(x), C(y)).
    Lower values (~0.2-0.55) mean two adjacent windows share heavy structural templates.
    """
    bx = text_a.strip().encode("utf-8")
    by = text_b.strip().encode("utf-8")
    if not bx or not by:
        return 1.0
    cx = len(zlib.compress(bx, level=9))
    cy = len(zlib.compress(by, level=9))
    cxy = min(
        len(zlib.compress(bx + by, level=9)),
        len(zlib.compress(by + bx, level=9)),
    )
    denom = max(cx, cy)
    if denom <= 0:
        return 1.0
    score = (cxy - min(cx, cy)) / denom
    return max(0.0, min(1.0, score))


def audit_invisible_chars(paragraphs: Sequence[str]) -> List[Dict]:
    """Scan paragraphs for hidden zero-width characters, soft hyphens, or stray BOMs."""
    alerts: List[Dict] = []
    for idx, para in enumerate(paragraphs):
        hits = RE_INVISIBLE_CHARS.findall(para)
        if not hits:
            continue
        counts = Counter(INVISIBLE_CHAR_NAMES[c] for c in hits)
        alerts.append(
            {
                "paragraph_index": idx,
                "total_count": len(hits),
                "codepoints": dict(counts),
                "message": (
                    f"检测到 {len(hits)} 个隐藏不可见字符 {dict(counts)}，"
                    "疑为网页/AI 对话框复制残留，建议清理后再提交查重"
                ),
            }
        )
    return alerts


def consecutive_opening_collisions(
    paragraphs: Sequence[str], prefix_len: int = 4, min_run: int = 3
) -> List[Dict]:
    """Flag >= min_run consecutive non-empty paragraphs sharing the same opening prefix."""
    clean = [(idx, re.sub(r"\s+", "", p)) for idx, p in enumerate(paragraphs) if p.strip()]
    collisions: List[Dict] = []
    i = 0
    while i < len(clean):
        pref = clean[i][1][:prefix_len]
        if len(pref) < prefix_len:
            i += 1
            continue
        j = i + 1
        while j < len(clean) and clean[j][1][:prefix_len] == pref:
            j += 1
        if (j - i) >= min_run:
            collisions.append(
                {
                    "paragraph_indices": [clean[k][0] for k in range(i, j)],
                    "shared_prefix": pref,
                    "count": j - i,
                }
            )
        i = j
    return collisions


@dataclass
class WindowRhythmAlert:
    paragraph_indices: List[int]
    char_count: int
    sentence_cv: float | None
    mattr: float
    zlib_ratio_utf8: float
    exempt_outline: bool
    flags: List[str] = field(default_factory=list)
    _joined_text: str = field(default="", repr=False)

    def to_dict(self) -> Dict:
        return {
            "paragraph_indices": self.paragraph_indices,
            "char_count": self.char_count,
            "sentence_cv": round(self.sentence_cv, 4) if self.sentence_cv is not None else None,
            "mattr": round(self.mattr, 4),
            "zlib_ratio_utf8": round(self.zlib_ratio_utf8, 4),
            "exempt_outline": self.exempt_outline,
            "flags": self.flags,
        }


def profile_cross_paragraph_windows(
    paragraphs: Sequence[str],
    *,
    min_window_chars: int = 300,
    max_window_chars: int = 550,
    cv_threshold: float = 0.30,
    mattr_threshold: float = 0.52,
    zlib_ratio_threshold: float = 0.42,
    ncd_low_threshold: float = 0.58,
    zlib_drift_threshold: float = 0.14,
) -> Dict:
    """Group adjacent paragraphs into 300-550 char windows and flag monotone AI cadence,
    adjacent-window NCD/compression boundary drift, and hidden zero-width characters."""
    windows: List[WindowRhythmAlert] = []
    buf_idx: List[int] = []
    buf_txt: List[str] = []
    buf_len = 0

    def _flush() -> None:
        nonlocal buf_idx, buf_txt, buf_len
        if not buf_idx:
            return
        joined = "\n".join(buf_txt)
        exempt = bool(RE_OUTLINE_HINT.search(joined))
        cv = sentence_length_cv(joined)
        mattr = compute_mattr(joined)
        z_ratio = compute_zlib_ratio_utf8(joined)
        flags: List[str] = []
        if not exempt:
            if cv is not None and cv < cv_threshold:
                flags.append(
                    f"句长节奏过于均匀 (CV={cv:.2f} < {cv_threshold:.2f}，建议打破等长句)"
                )
            if buf_len >= min_window_chars and mattr < mattr_threshold:
                flags.append(
                    f"滑窗词汇多样性偏低 (MATTR={mattr:.2f} < {mattr_threshold:.2f})"
                )
            if buf_len >= min_window_chars and z_ratio < zlib_ratio_threshold:
                flags.append(
                    f"UTF-8 压缩率偏低 (zlib={z_ratio:.2f} < {zlib_ratio_threshold:.2f}，模板化重复偏高)"
                )
        windows.append(
            WindowRhythmAlert(
                paragraph_indices=list(buf_idx),
                char_count=buf_len,
                sentence_cv=cv,
                mattr=mattr,
                zlib_ratio_utf8=z_ratio,
                exempt_outline=exempt,
                flags=flags,
                _joined_text=joined,
            )
        )
        buf_idx, buf_txt, buf_len = [], [], 0

    for idx, para in enumerate(paragraphs):
        clean = para.strip()
        if not clean:
            continue
        if buf_len > 0 and (buf_len + len(clean)) > max_window_chars and buf_len >= min_window_chars:
            _flush()
        buf_idx.append(idx)
        buf_txt.append(clean)
        buf_len += len(clean)
        if buf_len >= min_window_chars:
            _flush()

    _flush()

    # Adjacent-window boundary drift & structural-clone detection (symmetric NCD + zlib delta)
    boundary_drifts: List[Dict] = []
    for i in range(len(windows) - 1):
        w1, w2 = windows[i], windows[i + 1]
        if w1.exempt_outline or w2.exempt_outline:
            continue
        if w1.char_count < min_window_chars or w2.char_count < min_window_chars:
            continue
        ncd_val = symmetric_ncd(w1._joined_text, w2._joined_text)
        z_delta = abs(w1.zlib_ratio_utf8 - w2.zlib_ratio_utf8)
        reasons: List[str] = []
        if ncd_val < ncd_low_threshold:
            reasons.append(
                f"相邻滑窗结构同构度过高 (NCD={ncd_val:.2f} < {ncd_low_threshold:.2f}，疑似连续复用模板句式)"
            )
        if z_delta >= zlib_drift_threshold:
            reasons.append(
                f"相邻滑窗压缩率骤变 (Δzlib={z_delta:.2f} >= {zlib_drift_threshold:.2f}，疑似手写与AI段拼接断层)"
            )
        if reasons:
            boundary_drifts.append(
                {
                    "left_paragraphs": w1.paragraph_indices,
                    "right_paragraphs": w2.paragraph_indices,
                    "adjacent_ncd": round(ncd_val, 4),
                    "zlib_ratio_delta": round(z_delta, 4),
                    "reasons": reasons,
                }
            )

    opening_alerts = consecutive_opening_collisions(paragraphs)
    invisible_alerts = audit_invisible_chars(paragraphs)
    flagged_windows = [w.to_dict() for w in windows if w.flags]

    return {
        "note": "零 GPU 本地节奏与边界代理提示（含 UTF-8 zlib、相邻滑窗 NCD 与零宽字符体检），不等同于知网/维普官方分数。",
        "window_count": len(windows),
        "flagged_window_count": len(flagged_windows),
        "flagged_windows": flagged_windows,
        "boundary_drifts": boundary_drifts,
        "opening_collisions": opening_alerts,
        "invisible_char_count": sum(a["total_count"] for a in invisible_alerts),
        "invisible_char_alerts": invisible_alerts,
    }
