"""Zero-GPU cross-paragraph rhythm profiler (300-550 char sliding window).

Clean-room statistical proxy synthesized from tbhb/vale-ai-tells (MIT) and
k1y0miiii/ru-ai-text-detector (MIT).

IMPORTANT: These metrics are strictly zero-GPU local proxy hints for identifying
monotone/templated prose windows before official CNKI/CQVIP canary testing.
They are NOT commercial detector scores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
from typing import Dict, List, Sequence

RE_SENT_SPLIT = re.compile(r"[。！？!?]+")
RE_TOKEN_ZH_EN = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{1,2}")
RE_OUTLINE_HINT = re.compile(r"本文(?:共分|主要结构|章节安排)|第[一二三四五六七]章(?:主要|介绍|论述)")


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
    exempt_outline: bool
    flags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "paragraph_indices": self.paragraph_indices,
            "char_count": self.char_count,
            "sentence_cv": round(self.sentence_cv, 4) if self.sentence_cv is not None else None,
            "mattr": round(self.mattr, 4),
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
) -> Dict:
    """Group adjacent paragraphs into 300-550 char windows and flag monotone AI cadence."""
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
        windows.append(
            WindowRhythmAlert(
                paragraph_indices=list(buf_idx),
                char_count=buf_len,
                sentence_cv=cv,
                mattr=mattr,
                exempt_outline=exempt,
                flags=flags,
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
    opening_alerts = consecutive_opening_collisions(paragraphs)
    flagged_windows = [w.to_dict() for w in windows if w.flags]

    return {
        "note": "零 GPU 本地节奏代理提示，仅用于定位均匀模板窗口，不等同于知网/维普官方分数。",
        "window_count": len(windows),
        "flagged_window_count": len(flagged_windows),
        "flagged_windows": flagged_windows,
        "opening_collisions": opening_alerts,
    }
