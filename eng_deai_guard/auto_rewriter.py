"""Clean-room end-to-end guarded auto-rewrite engine for engineering .docx theses (R08).

Clean-room synthesis of permissive MIT / Apache-2.0 open-source engineering patterns:
- Guarded LLM generation -> deterministic validation -> structured error-feedback
  retry loop inspired by ndcorder/outputguard (MIT) and vibeeval/deslop (MIT).
- Fail-closed fallback (preserve original paragraph verbatim if recovery fails)
  and resumable hash-keyed checkpoint cache inspired by Mengqi-Lei/texglot (Apache-2.0).
- Pure stdlib urllib.request OpenAI-compatible HTTP transport (zero new pip deps,
  supporting DeepSeek, Gemini OpenAI-compat, OpenAI, and local Ollama) inspired by
  Kuig/UnifiedAiClient (MIT).

Non-negotiable engineering guardrails:
1. Only SAFE_PROSE paragraphs are ever eligible; paragraphs containing OMML equations
   (<m:oMath>/<m:oMathPara>), Word fields (<w:fldChar>/<w:instrText>), drawings,
   footnotes, or non-citation sub/superscripts are strictly skipped.
2. Headings, figure/table captions, and bibliography entries are excluded in standalone mode.
3. Every candidate rewrite MUST pass `validator.validate_pair` (100% numeric/unit/GB-standard/
   model/citation/boundary-qualifier preservation). Any drift triggers structured retry;
   exhausted retries fail closed and keep the original paragraph untouched.
4. Accepted rewrites are committed solely via `ooxml_guard.safe_apply_rewrites`, which
   enforces the post-save SHA-256 XML invariance gate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import urllib.error
import urllib.request

from docx import Document

from .canary_and_align import align_report_to_docx
from .html_evidence_report import export_html_evidence_report
from .ooxml_comments import attach_docx_comments
from .ooxml_guard import inspect_docx, safe_apply_rewrites
from .provenance import append_event
from .rhythm_profiler import profile_cross_paragraph_windows, sentence_length_cv
from .validator import (
    BANNED_CLICHES_ZH,
    BANNED_EN_WORDS,
    CQVIP_EXTRA_BANNED,
    Platform,
    extract_entities,
    validate_pair,
)

# Type alias for pluggable LLM backend: takes OpenAI-style messages list, returns text.
RewriteBackendFn = Callable[[List[Dict[str, str]]], str]

PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "deepseek": {
        "api_base": "https://api.deepseek.com/v1",
        "key_env": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
    },
    "openai": {
        "api_base": "https://api.openai.com/v1",
        "key_env": "OPENAI_API_KEY",
        "model": "gpt-4o-mini",
    },
    "gemini": {
        "api_base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "key_env": "GEMINI_API_KEY",
        "model": "gemini-2.5-flash",
    },
    "ollama": {
        "api_base": "http://127.0.0.1:11434/v1",
        "key_env": "",
        "model": "qwen2.5:14b",
    },
}

# Standalone AI-flavor phrases (beyond validator.BANNED_CLICHES_ZH) used for local pre-screening.
STANDALONE_AI_TELLS_ZH: Tuple[str, ...] = BANNED_CLICHES_ZH + (
    "需要注意的是",
    "值得注意的是",
    "不难发现",
    "由此可见",
    "具有重要意义",
    "奠定了坚实基础",
    "提供了有力支撑",
    "极大提升了",
    "显著提高了",
    "与此同时",
)

# Patterns to exclude structural paragraphs from standalone prose rewriting.
RE_HEADING_TEXT = re.compile(
    r"^\s*(?:第[一二三四五六七八九十\d]+章|\d+(?:\.\d+){0,3}\s+\S|"
    r"摘\s*要|Abstract|目\s*录|参考文献|致\s*谢|附\s*录|符号说明)\s*$",
    re.IGNORECASE,
)
RE_CAPTION_TEXT = re.compile(r"^\s*(?:图|表|Fig\.?|Table)\s*\d+", re.IGNORECASE)
RE_REF_HEADING = re.compile(r"^\s*(?:参考文献|References)\s*$", re.IGNORECASE)
RE_REF_ENTRY = re.compile(r"^\s*\[\s*\d+\s*\]")

# Response cleanup regexes.
RE_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
RE_CODE_FENCE = re.compile(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n```\s*$", re.DOTALL)
RE_CHATTY_PREAMBLE = re.compile(
    r"^\s*(?:以下是)?(?:改写|修改|优化|降重|润色)(?:后)?(?:的)?(?:段落|文本|结果|版本)?(?:如下)?\s*[：:]\s*\n?"
    r"|^\s*(?:Rewritten|Revised|Updated)\s+(?:paragraph|text|version)\s*:\s*\n?",
    re.IGNORECASE,
)


def sanitize_llm_output(raw: str) -> str:
    """Strip reasoning tags, Markdown code fences, and chatty preambles from LLM output."""
    text = RE_THINK_BLOCK.sub("", raw or "").strip()
    fence = RE_CODE_FENCE.match(text)
    if fence:
        text = fence.group(1).strip()
    text = RE_CHATTY_PREAMBLE.sub("", text).strip()
    # Strip matching surrounding quotes if the LLM wrapped the whole paragraph.
    if len(text) >= 2 and (
        (text[0] == "“" and text[-1] == "”")
        or (text[0] == '"' and text[-1] == '"')
    ):
        text = text[1:-1].strip()
    # Keep single-paragraph structure (no stray internal blank lines).
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "".join(lines) if all(
        re.search(r"[\u4e00-\u9fff]", ln) for ln in lines
    ) else " ".join(lines)


class OpenAICompatibleBackend:
    """Zero-dependency OpenAI-compatible HTTP client using Python stdlib urllib."""

    def __init__(
        self,
        *,
        api_base: str,
        model: str,
        api_key: str = "",
        temperature: float = 0.35,
        timeout: int = 90,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.timeout = timeout

    @classmethod
    def from_env(
        cls,
        *,
        preset: Optional[str] = None,
        api_base: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.35,
        timeout: int = 90,
    ) -> "OpenAICompatibleBackend":
        preset_cfg = PROVIDER_PRESETS.get((preset or "").lower(), {})
        resolved_base = (
            api_base
            or os.environ.get("DEAI_API_BASE")
            or (
                os.environ.get("OLLAMA_HOST", "").rstrip("/") + "/v1"
                if (preset or "").lower() == "ollama" and os.environ.get("OLLAMA_HOST")
                else ""
            )
            or preset_cfg.get("api_base")
            or os.environ.get("OPENAI_API_BASE")
            or ""
        )
        resolved_model = (
            model
            or os.environ.get("DEAI_MODEL")
            or preset_cfg.get("model")
            or os.environ.get("OPENAI_MODEL")
            or ""
        )
        key_env = preset_cfg.get("key_env", "")
        resolved_key = (
            api_key
            or os.environ.get("DEAI_API_KEY")
            or (os.environ.get(key_env) if key_env else "")
            or os.environ.get("OPENAI_API_KEY")
            or ""
        )
        if not resolved_base or not resolved_model:
            raise ValueError(
                "Missing LLM configuration: pass --preset (deepseek|gemini|openai|ollama) "
                "or set DEAI_API_BASE / DEAI_MODEL."
            )
        if (preset or "").lower() != "ollama" and not resolved_key and "127.0.0.1" not in resolved_base and "localhost" not in resolved_base:
            raise ValueError(
                "Missing API key: set DEAI_API_KEY (or provider-specific key env var) or pass --api-key."
            )
        return cls(
            api_base=resolved_base,
            model=resolved_model,
            api_key=resolved_key,
            temperature=temperature,
            timeout=timeout,
        )

    def __call__(self, messages: List[Dict[str, str]]) -> str:
        url = f"{self.api_base}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
        }
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "eng-deai-guard/0.8",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"LLM HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM network error: {exc.reason}") from exc

        choices = body.get("choices") or []
        if not choices:
            raise RuntimeError("LLM response contained no choices.")
        return str(choices[0].get("message", {}).get("content", "")).strip()


class RuleBasedLocalBackend:
    """Deterministic zero-API local cliché/template cleaner (guaranteed zero-loss)."""

    _ZH_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
        ("综上所述，", ""),
        ("综上所述,", ""),
        ("总而言之，", ""),
        ("值得一提的是，", ""),
        ("不可否认的是，", ""),
        ("显而易见的是，", ""),
        ("毋庸置疑，", ""),
        ("需要注意的是，", ""),
        ("值得注意的是，", ""),
        ("不难发现，", ""),
        ("由此可见，", "据此，"),
        ("此外，", "另外，"),
        ("与此同时，", "同时，"),
        ("具有重要意义。", "具有工程参考价值。"),
        ("奠定了坚实基础", "提供设计依据"),
        ("提供了有力支撑", "提供计算依据"),
        ("极大提升了", "提高了"),
        ("显著提高了", "提高了"),
    )

    def __call__(self, messages: List[Dict[str, str]]) -> str:
        # Extract original paragraph marked between <<<ORIGINAL>>> and <<<END>>>
        user_msg = ""
        for m in messages:
            if m.get("role") == "user":
                user_msg = m.get("content", "")
                break
        match = re.search(r"<<<ORIGINAL>>>\s*(.*?)\s*<<<END>>>", user_msg, re.DOTALL)
        text = match.group(1).strip() if match else user_msg.strip()
        out = text
        for old, new in self._ZH_REPLACEMENTS:
            out = out.replace(old, new)
        # Replace unshielded suspense em-dash '——' only when not adjacent to standard/digit.
        out = re.sub(r"(?<![A-Za-z0-9.])——(?![0-9])", "，", out)
        # Collapse double punctuation.
        out = re.sub(r"，{2,}", "，", out)
        return out.strip()


@dataclass
class RewriteCandidate:
    """A SAFE_PROSE paragraph selected for guarded auto-rewriting."""

    paragraph_index: int
    original_text: str
    reasons: List[str] = field(default_factory=list)
    source: str = "standalone_scan"  # "official_report" | "standalone_scan" | "all_safe"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "paragraph_index": self.paragraph_index,
            "char_count": len(self.original_text),
            "source": self.source,
            "reasons": self.reasons,
            "preview": self.original_text[:80] + ("..." if len(self.original_text) > 80 else ""),
        }


def _is_structural_exclusion(text: str, style_name: str, in_references: bool) -> bool:
    if in_references:
        return True
    if style_name.lower().startswith("heading") or "标题" in style_name:
        return True
    if RE_HEADING_TEXT.match(text):
        return True
    if RE_CAPTION_TEXT.match(text):
        return True
    if RE_REF_ENTRY.match(text):
        return True
    return False


def _scan_paragraph_ai_tells(text: str, platform: Platform) -> List[str]:
    """Detect deterministic local AI-flavor signals in a single paragraph."""
    reasons: List[str] = []
    inv = extract_entities(text)
    prose = inv.shielded_text

    if platform in ("cnki", "cqvip"):
        for tell in STANDALONE_AI_TELLS_ZH:
            if tell in prose:
                reasons.append(f"命中高频AI套话/过渡语: {tell}")
        if "——" in prose:
            reasons.append("散文含连续破折号 '——'")
        if platform == "cqvip":
            for extra in CQVIP_EXTRA_BANNED:
                if extra in prose:
                    reasons.append(f"命中维普高风险词: {extra}")
            if "？" in prose or "?" in prose:
                reasons.append("维普模式含问号")
            prose_no_formula = re.sub(r"(?:式中|其中)：", "", prose)
            if "：" in prose_no_formula or "；" in prose_no_formula:
                reasons.append("维普模式含非公式冒号/分号")
        else:
            for sent in re.split(r"[。！？]", prose):
                s = sent.strip()
                if len(s) > 170 or s.count("，") >= 7:
                    reasons.append(f"知网模式超长定语/葡萄串句 ({len(s)}字)")
                    break
            if len(re.findall(r"[其该它]", prose)) >= 5:
                reasons.append("知网模式代词 '其/该/它' 密集 (>=5次)")
    else:
        lower = prose.lower()
        for word in BANNED_EN_WORDS:
            if re.search(rf"\b{re.escape(word)}\b", lower):
                reasons.append(f"English LLM buzzword: {word}")
        if re.search(r"[—–]", prose):
            reasons.append("Unshielded em/en-dash in English abstract")

    return reasons


def select_rewrite_candidates(
    docx_path: str | Path,
    *,
    platform: Platform = "cnki",
    report_path: Optional[str | Path] = None,
    min_chars: int = 35,
    min_align_score: float = 0.30,
    rewrite_all_safe: bool = False,
) -> Dict[str, Any]:
    """Identify eligible SAFE_PROSE paragraphs for auto-rewriting (skipping protected/structural)."""
    doc = Document(str(docx_path))
    insp = inspect_docx(docx_path)
    status_by_idx = {p["index"]: p for p in insp["paragraphs"]}

    # Track structural exclusions (headings, captions, references).
    excluded_structural: List[int] = []
    protected_skipped: List[Dict[str, Any]] = []
    eligible_indices: set[int] = set()
    in_references = False

    for idx, p in enumerate(doc.paragraphs):
        txt = p.text.strip()
        if RE_REF_HEADING.match(txt):
            in_references = True
        info = status_by_idx[idx]
        if info["status"] == "PROTECTED_FORMULA_OR_FIELD":
            protected_skipped.append(
                {
                    "paragraph_index": idx,
                    "reasons": info["reasons"],
                    "preview": info["preview"],
                }
            )
            continue
        if info["status"] != "SAFE_PROSE" or len(txt) < min_chars:
            continue
        style_name = p.style.name if p.style is not None else ""
        if _is_structural_exclusion(txt, style_name, in_references):
            excluded_structural.append(idx)
            continue
        eligible_indices.add(idx)

    candidates: List[RewriteCandidate] = []
    if report_path is not None:
        aligned = align_report_to_docx(report_path, docx_path, min_score=min_align_score)
        seen_idx: set[int] = set()
        for item in aligned.get("aligned", []):
            p_idx = item["paragraph_index"]
            if p_idx in seen_idx or p_idx not in eligible_indices:
                continue
            if item.get("action") != "AUTO_REWRITE_CANDIDATE":
                continue
            seen_idx.add(p_idx)
            candidates.append(
                RewriteCandidate(
                    paragraph_index=p_idx,
                    original_text=doc.paragraphs[p_idx].text.strip(),
                    reasons=[
                        f"官方报告标红对齐 (score={item.get('match_score')}, severity={item.get('severity')})"
                    ],
                    source="official_report",
                )
            )
    else:
        # Standalone mode: rhythm profiler + single-paragraph AI-tell scan.
        rhythm = profile_cross_paragraph_windows([p.text for p in doc.paragraphs])
        rhythm_reasons: Dict[int, List[str]] = {}
        for win in rhythm.get("flagged_windows", []):
            for p_idx in win["paragraph_indices"]:
                rhythm_reasons.setdefault(p_idx, []).extend(win["flags"])
        for col in rhythm.get("opening_collisions", []):
            for p_idx in col["paragraph_indices"]:
                rhythm_reasons.setdefault(p_idx, []).append(
                    f"连续段落同开头碰撞 ('{col['shared_prefix']}')"
                )

        for idx in sorted(eligible_indices):
            txt = doc.paragraphs[idx].text.strip()
            reasons = _scan_paragraph_ai_tells(txt, platform=platform)
            if idx in rhythm_reasons:
                reasons.extend(rhythm_reasons[idx])
            dedup = list(dict.fromkeys(reasons))
            if dedup or rewrite_all_safe:
                candidates.append(
                    RewriteCandidate(
                        paragraph_index=idx,
                        original_text=txt,
                        reasons=dedup if dedup else ["rewrite_all_safe=True"],
                        source="standalone_scan" if dedup else "all_safe",
                    )
                )

    return {
        "file": str(docx_path),
        "platform": platform,
        "mode": "official_report" if report_path is not None else "standalone_scan",
        "candidate_count": len(candidates),
        "protected_skipped_count": len(protected_skipped),
        "excluded_structural_count": len(excluded_structural),
        "candidates": candidates,
        "protected_skipped": protected_skipped,
    }


def build_rewrite_messages(
    original: str,
    *,
    platform: Platform = "cnki",
    reasons: Sequence[str] = (),
) -> List[Dict[str, str]]:
    """Build strict engineering-safe de-AI rewrite prompt for the target platform."""
    inv = extract_entities(original)
    locked_summary = {k: v for k, v in inv.as_dict().items() if v}

    if platform == "cqvip":
        style_rule = (
            "改写风格（维普工程平实风）：拆分为 20–48 字朴素短陈述句；"
            "严禁问号、破折号、非公式冒号与分号；严禁“综上所述/值得一提的是/此外/并非…而是”等 AI 套话。"
        )
    elif platform == "en_abstract":
        style_rule = (
            "Rewrite style (plain engineering academic English): concise direct sentences, "
            "no em/en-dashes outside ranges/standards, no LLM buzzwords (delve, underscore, pivotal, holistic, leverage, foster)."
        )
    else:
        style_rule = (
            "改写风格（知网工科平实风）：拆解多层定语“葡萄串”与超长句，以 2–3 个关联短分句为主，"
            "减少“其/该/它”代词堆叠，去除“综上所述/值得一提的是/具有重要意义”等 AI 模板套话，保持机械/化工设备设计说明书客观口吻。"
        )

    sys_prompt = (
        "你是机械工程与过程装备毕业设计文字审校专家。任务是在 100% 零损耗保留全部工程事实的前提下，"
        "去除段落中的 AI 模板腔与套话，使其呈现自然平实的工科书面表达。\n"
        "【铁律（违反任何一条将自动拒收）】：\n"
        "1. 必须原样保留原文中每一个数字（含 1-2 位小整数）、小数、正负号、物理单位、管径规格、材料牌号、设备型号、国标/规范号、引文上标编号（如 [1-3]、[4,5]）以及边界限定词（如 无需膨胀节/小于/满足/不超过）。\n"
        "2. 严禁凭空编造任何新数字、新文献编号或新结论。\n"
        f"3. {style_rule}\n"
        "4. 只输出改写后的纯正文段落本身，不要输出解释、前缀、引号或 Markdown 代码块。"
    )

    reason_str = "；".join(reasons) if reasons else "常规工科去 AI 味润色"
    user_prompt = (
        f"检测到的嫌疑信号：{reason_str}\n"
        f"必须 100% 锁定不变的工程实体清单：{json.dumps(locked_summary, ensure_ascii=False)}\n\n"
        f"<<<ORIGINAL>>>\n{original}\n<<<END>>>"
    )
    return [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_retry_feedback_message(
    hard_errors: Sequence[str], style_warnings: Sequence[str], strict_style: bool
) -> str:
    """Format deterministic validator errors into a targeted retry instruction."""
    lines = ["你刚才的改写未通过工科零损耗硬校验，请严格修正以下全部问题后重新输出完整改写段落："]
    for err in hard_errors:
        lines.append(f"- [硬错误/必须修复] {err}")
    if strict_style:
        for warn in style_warnings:
            lines.append(f"- [风格违规/必须修复] {warn}")
    lines.append("要求：只输出修正后的纯正文段落，不要包含任何解释或代码块。")
    return "\n".join(lines)


@dataclass
class ParagraphRewriteOutcome:
    """Outcome of guarded auto-rewriting a single paragraph."""

    paragraph_index: int
    status: str  # "ACCEPTED" | "CACHED" | "FAILED_KEPT_ORIGINAL"
    attempts: int
    original_text: str
    final_text: str
    last_hard_errors: List[str] = field(default_factory=list)
    last_style_warnings: List[str] = field(default_factory=list)
    variants_generated: int = 1
    variants_accepted: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "paragraph_index": self.paragraph_index,
            "status": self.status,
            "attempts": self.attempts,
            "variants_generated": self.variants_generated,
            "variants_accepted": self.variants_accepted,
            "last_hard_errors": self.last_hard_errors,
            "last_style_warnings": self.last_style_warnings,
            "original_preview": self.original_text[:60],
            "final_preview": self.final_text[:60],
        }


def rewrite_paragraph_with_guard(
    paragraph_index: int,
    original_text: str,
    backend: RewriteBackendFn,
    *,
    platform: Platform = "cnki",
    strict_style: bool = False,
    max_retries: int = 3,
    reasons: Sequence[str] = (),
) -> ParagraphRewriteOutcome:
    """Run generate -> validate_pair -> structured retry loop; fail closed to original."""
    messages = build_rewrite_messages(original_text, platform=platform, reasons=reasons)
    last_hard_errors: List[str] = []
    last_style_warnings: List[str] = []
    total_attempts = max(1, max_retries)

    for attempt in range(1, total_attempts + 1):
        try:
            raw_reply = backend(messages)
        except Exception as exc:
            last_hard_errors = [f"[后端调用异常] {exc}"]
            continue

        candidate = sanitize_llm_output(raw_reply)
        res = validate_pair(
            original_text,
            candidate,
            platform=platform,
            strict_style=strict_style,
        )
        if res.passed:
            return ParagraphRewriteOutcome(
                paragraph_index=paragraph_index,
                status="ACCEPTED",
                attempts=attempt,
                original_text=original_text,
                final_text=candidate,
                last_hard_errors=[],
                last_style_warnings=res.style_warnings,
            )

        last_hard_errors = list(res.hard_errors)
        last_style_warnings = list(res.style_warnings)
        messages = list(messages) + [
            {"role": "assistant", "content": candidate},
            {
                "role": "user",
                "content": build_retry_feedback_message(
                    last_hard_errors, last_style_warnings, strict_style=strict_style
                ),
            },
        ]

    return ParagraphRewriteOutcome(
        paragraph_index=paragraph_index,
        status="FAILED_KEPT_ORIGINAL",
        attempts=total_attempts,
        original_text=original_text,
        final_text=original_text,
        last_hard_errors=last_hard_errors,
        last_style_warnings=last_style_warnings,
    )


def select_best_variant(
    original_text: str,
    candidates: Sequence[ParagraphRewriteOutcome],
    *,
    max_pair_sim: float = 0.78,
) -> Optional[ParagraphRewriteOutcome]:
    """Deterministically rank zero-loss passing variants by style cleanliness, rhythm CV, and de-AI freshness."""
    passing = [c for c in candidates if c.status == "ACCEPTED"]
    if not passing:
        return None

    def _score_key(item: ParagraphRewriteOutcome) -> Tuple[int, float, float]:
        warn_penalty = len(item.last_style_warnings)
        cv = sentence_length_cv(item.final_text, min_sentences=2)
        cv_val = cv if cv is not None else 0.0
        orig_sim = SequenceMatcher(None, original_text, item.final_text).ratio()
        # Minimize warnings, maximize CV, minimize similarity to original AI draft.
        return (warn_penalty, -round(cv_val, 4), round(orig_sim, 4))

    # Rank all passing candidates by quality FIRST so cleaner variants never get shadowed by noisy ones.
    ranked = sorted(passing, key=_score_key)
    diverse: List[ParagraphRewriteOutcome] = []
    for cand in ranked:
        if all(
            SequenceMatcher(None, cand.final_text, kept.final_text).ratio() < max_pair_sim
            for kept in diverse
        ):
            diverse.append(cand)
    return diverse[0] if diverse else ranked[0]


def rewrite_paragraph_multi_variant(
    paragraph_index: int,
    original_text: str,
    backend: RewriteBackendFn,
    *,
    variants: int = 3,
    platform: Platform = "cnki",
    strict_style: bool = False,
    max_retries: int = 3,
    max_pair_sim: float = 0.78,
    reasons: Sequence[str] = (),
) -> ParagraphRewriteOutcome:
    """Generate N diverse shadow-clone variants, validate each, and pick the best zero-loss candidate."""
    n = max(1, variants)
    if n == 1:
        res = rewrite_paragraph_with_guard(
            paragraph_index,
            original_text,
            backend,
            platform=platform,
            strict_style=strict_style,
            max_retries=max_retries,
            reasons=reasons,
        )
        res.variants_generated = 1
        res.variants_accepted = 1 if res.status == "ACCEPTED" else 0
        return res

    collected: List[ParagraphRewriteOutcome] = []
    total_attempts = 0
    for v_idx in range(1, n + 1):
        extra_reasons = list(reasons)
        if v_idx > 1:
            extra_reasons.append(f"影分身变体#{v_idx}：请采用与常规不同的句式节奏和开头结构")
        out = rewrite_paragraph_with_guard(
            paragraph_index,
            original_text,
            backend,
            platform=platform,
            strict_style=strict_style,
            max_retries=max_retries,
            reasons=extra_reasons,
        )
        total_attempts += out.attempts
        collected.append(out)

    best = select_best_variant(original_text, collected, max_pair_sim=max_pair_sim)
    accepted_count = sum(1 for c in collected if c.status == "ACCEPTED")
    if best is not None:
        best.attempts = total_attempts
        best.variants_generated = n
        best.variants_accepted = accepted_count
        return best

    last = collected[-1]
    last.attempts = total_attempts
    last.variants_generated = n
    last.variants_accepted = 0
    return last


def _cache_key(original: str, platform: Platform, model_tag: str) -> str:
    raw = f"{platform}::{model_tag}::{original}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_cache(cache_path: Optional[str | Path]) -> Dict[str, str]:
    if not cache_path:
        return {}
    p = Path(cache_path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_cache(cache_path: Optional[str | Path], cache: Dict[str, str]) -> None:
    if not cache_path:
        return
    p = Path(cache_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def auto_rewrite_docx(
    src_docx: str | Path,
    out_docx: str | Path,
    backend: Optional[RewriteBackendFn] = None,
    *,
    platform: Platform = "cnki",
    report_path: Optional[str | Path] = None,
    strict_style: bool = False,
    max_retries: int = 3,
    variants: int = 1,
    max_pair_sim: float = 0.78,
    comment_protected: bool = False,
    min_chars: int = 35,
    rewrite_all_safe: bool = False,
    dry_run: bool = False,
    cache_path: Optional[str | Path] = None,
    audit_log: Optional[str | Path] = None,
    report_html: Optional[str | Path] = None,
    model_tag: str = "custom",
) -> Dict[str, Any]:
    """End-to-end guarded auto-rewrite pipeline for an engineering .docx thesis."""
    selection = select_rewrite_candidates(
        src_docx,
        platform=platform,
        report_path=report_path,
        min_chars=min_chars,
        rewrite_all_safe=rewrite_all_safe,
    )
    candidates: List[RewriteCandidate] = selection["candidates"]

    if dry_run:
        return {
            "dry_run": True,
            "src": str(src_docx),
            "platform": platform,
            "mode": selection["mode"],
            "candidate_count": len(candidates),
            "protected_skipped_count": selection["protected_skipped_count"],
            "excluded_structural_count": selection["excluded_structural_count"],
            "candidates": [c.to_dict() for c in candidates],
            "protected_skipped": selection["protected_skipped"],
        }

    if backend is None:
        raise ValueError("A rewrite backend must be provided when dry_run=False.")

    cache = _load_cache(cache_path)
    outcomes: List[ParagraphRewriteOutcome] = []
    accepted_map: Dict[int, str] = {}

    for cand in candidates:
        key = _cache_key(cand.original_text, platform, model_tag)
        if key in cache:
            cached_text = cache[key]
            recheck = validate_pair(
                cand.original_text,
                cached_text,
                platform=platform,
                strict_style=strict_style,
            )
            if recheck.passed:
                outcome = ParagraphRewriteOutcome(
                    paragraph_index=cand.paragraph_index,
                    status="CACHED",
                    attempts=0,
                    original_text=cand.original_text,
                    final_text=cached_text,
                )
                outcomes.append(outcome)
                accepted_map[cand.paragraph_index] = cached_text
                continue

        outcome = rewrite_paragraph_multi_variant(
            cand.paragraph_index,
            cand.original_text,
            backend,
            variants=variants,
            platform=platform,
            strict_style=strict_style,
            max_retries=max_retries,
            max_pair_sim=max_pair_sim,
            reasons=cand.reasons,
        )
        outcomes.append(outcome)
        if outcome.status == "ACCEPTED":
            accepted_map[cand.paragraph_index] = outcome.final_text
            cache[key] = outcome.final_text
            _save_cache(cache_path, cache)
            if audit_log is not None:
                append_event(
                    audit_log,
                    stage="auto_rewrite",
                    status="ACCEPTED",
                    payload={
                        "paragraph_index": cand.paragraph_index,
                        "attempts": outcome.attempts,
                        "platform": platform,
                        "model": model_tag,
                    },
                )
        else:
            if audit_log is not None:
                append_event(
                    audit_log,
                    stage="auto_rewrite",
                    status="FAILED_KEPT_ORIGINAL",
                    payload={
                        "paragraph_index": cand.paragraph_index,
                        "attempts": outcome.attempts,
                        "errors": outcome.last_hard_errors,
                    },
                )

    apply_summary: Dict[str, Any]
    if accepted_map:
        apply_summary = safe_apply_rewrites(
            src_docx,
            out_docx,
            accepted_map,
            platform=platform,
            strict_style=strict_style,
            audit_log=audit_log,
        )
    else:
        Path(out_docx).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src_docx), str(out_docx))
        apply_summary = {
            "src": str(src_docx),
            "out": str(out_docx),
            "applied_count": 0,
            "applied": [],
            "skipped_protected": [],
            "failed_validation": [],
            "xml_invariance_verified": True,
        }

    comment_summary = None
    if comment_protected and selection["protected_skipped"]:
        src_doc = Document(str(src_docx))
        comments_map: Dict[int, str] = {}
        for item in selection["protected_skipped"]:
            p_idx = item["paragraph_index"]
            p_txt = src_doc.paragraphs[p_idx].text.strip()
            if not p_txt:
                continue
            tells = _scan_paragraph_ai_tells(p_txt, platform=platform)
            if not tells:
                continue
            suggestion_out = rewrite_paragraph_with_guard(
                p_idx,
                p_txt,
                backend,
                platform=platform,
                strict_style=strict_style,
                max_retries=max_retries,
                reasons=tells,
            )
            reasons_str = "；".join(item["reasons"])
            tells_str = "；".join(tells)
            if suggestion_out.status == "ACCEPTED" and suggestion_out.final_text != p_txt:
                comment_body = (
                    f"[工科降AI人工核对建议] 本段含受保护元素（{reasons_str}），已自动跳过正文直改以防破坏公式/域代码。\n"
                    f"检出信号：{tells_str}\n"
                    f"参考改写（已过零损校验，请人工对照公式位置回填）：\n{suggestion_out.final_text}"
                )
            else:
                comment_body = (
                    f"[工科降AI人工核对提示] 本段含受保护元素（{reasons_str}），已自动跳过正文直改。\n"
                    f"检出信号：{tells_str}\n"
                    "请保留全部公式/域代码与工程数值后人工微调散文表述。"
                )
            comments_map[p_idx] = comment_body

        if comments_map:
            comment_summary = attach_docx_comments(
                out_docx,
                out_docx,
                comments_map,
                author="eng_deai_guard",
                initials="EDG",
            )
            if audit_log is not None:
                append_event(
                    audit_log,
                    stage="comment_protected",
                    status="ATTACHED",
                    payload={
                        "attached_count": comment_summary["attached_count"],
                        "paragraph_indices": sorted(comments_map.keys()),
                    },
                )

    html_summary = None
    if report_html is not None:
        html_summary = export_html_evidence_report(
            out_docx,
            report_html,
            before_docx=src_docx,
            audit_log=audit_log,
        )

    accepted_count = sum(1 for o in outcomes if o.status in ("ACCEPTED", "CACHED"))
    failed_count = sum(1 for o in outcomes if o.status == "FAILED_KEPT_ORIGINAL")

    return {
        "dry_run": False,
        "src": str(src_docx),
        "out": str(out_docx),
        "platform": platform,
        "mode": selection["mode"],
        "candidate_count": len(candidates),
        "accepted_count": accepted_count,
        "failed_kept_original_count": failed_count,
        "protected_skipped_count": selection["protected_skipped_count"],
        "xml_invariance_verified": apply_summary.get("xml_invariance_verified", True),
        "variants": variants,
        "comment_protected_summary": comment_summary,
        "outcomes": [o.to_dict() for o in outcomes],
        "apply_summary": apply_summary,
        "report_html": html_summary,
    }
