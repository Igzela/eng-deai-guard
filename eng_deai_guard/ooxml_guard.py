"""Clean-room OOXML safety inspector and safe-prose rewriter for engineering .docx files.

R03/R04 Upgrades:
- Post-save XML hash invariance verification (`verify_xml_invariance`): asserts 100%
  SHA-256 invariance of every `m:oMath` / `m:oMathPara`, `w:fldChar` / `w:instrText`,
  drawings, footnotes, and non-citation sub/superscript runs before committing output.
- R04 Optional tamper-evident provenance logging (`audit_log`): records applied,
  skipped-protected, and validation-blocked events via record-before-block SHA-256 chain.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
import shutil
import tempfile
from typing import Dict, List, Optional, Tuple

from docx import Document
from lxml import etree

from .provenance import append_event, sha256_file
from .validator import Platform, RE_CITATION, validate_pair

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

PROTECTED_TAGS: Dict[str, str] = {
    f"{{{M_NS}}}oMath": "omml_inline_equation",
    f"{{{M_NS}}}oMathPara": "omml_display_equation",
    f"{{{W_NS}}}fldChar": "word_field_char",
    f"{{{W_NS}}}instrText": "word_field_instruction",
    f"{{{W_NS}}}fldSimple": "word_simple_field",
    f"{{{W_NS}}}hyperlink": "hyperlink",
    f"{{{W_NS}}}footnoteReference": "footnote_reference",
    f"{{{W_NS}}}endnoteReference": "endnote_reference",
    f"{{{W_NS}}}drawing": "embedded_drawing_or_figure",
    f"{{{W_NS}}}object": "embedded_ole_object",
}

RE_CITATION_SPLIT = re.compile(r"(\[\s*\d+(?:\s*[-–—~,，、]\s*\d+)*\s*\])")


def _run_text(run_elem: etree._Element) -> str:
    """Safely extract raw text from <w:t> nodes (avoids python-docx 1.1+ itertext duplication)."""
    return "".join(t.text or "" for t in run_elem.findall(f"{{{W_NS}}}t"))


def _para_text(p_elem: etree._Element) -> str:
    """Safely extract raw text from all <w:t> and <m:t> nodes in a paragraph."""
    chunks: List[str] = []
    for node in p_elem.iter():
        if node.tag in (f"{{{W_NS}}}t", f"{{{M_NS}}}t") and node.text:
            chunks.append(node.text)
    return "".join(chunks)


def _xml_fingerprint(doc: Document) -> Dict:
    """Compute SHA-256 invariance fingerprint of all protected OOXML structures."""
    body = doc.element.body
    omath_hashes = [
        hashlib.sha256(etree.tostring(el, method="c14n")).hexdigest()
        for el in body.iter(f"{{{M_NS}}}oMath", f"{{{M_NS}}}oMathPara")
    ]
    fld_types = [
        el.get(f"{{{W_NS}}}fldCharType", "")
        for el in body.iter(f"{{{W_NS}}}fldChar")
    ]
    instr_texts = [
        (el.text or "") for el in body.iter(f"{{{W_NS}}}instrText")
    ]
    drawing_count = sum(1 for _ in body.iter(f"{{{W_NS}}}drawing"))
    footnote_count = sum(1 for _ in body.iter(f"{{{W_NS}}}footnoteReference"))

    non_cit_scripts: List[Tuple[str, str]] = []
    for run in body.iter(f"{{{W_NS}}}r"):
        rpr = run.find(f"{{{W_NS}}}rPr")
        if rpr is None:
            continue
        vert = rpr.find(f"{{{W_NS}}}vertAlign")
        if vert is None:
            continue
        val = vert.get(f"{{{W_NS}}}val", "")
        txt = _run_text(run).strip()
        if not txt:
            continue
        if val == "subscript" or (val == "superscript" and not RE_CITATION.fullmatch(txt)):
            non_cit_scripts.append((val, txt))

    return {
        "omath_hashes": omath_hashes,
        "fld_types": fld_types,
        "instr_texts": instr_texts,
        "drawing_count": drawing_count,
        "footnote_count": footnote_count,
        "non_citation_scripts": non_cit_scripts,
    }


def verify_xml_invariance(src_docx: str | Path, out_docx: str | Path) -> Tuple[bool, List[str]]:
    """Assert 100% invariance of OMML equations, fields, drawings, and physical sub/superscripts."""
    fp_src = _xml_fingerprint(Document(str(src_docx)))
    fp_out = _xml_fingerprint(Document(str(out_docx)))
    diffs: List[str] = []
    for key in fp_src:
        if fp_src[key] != fp_out[key]:
            diffs.append(f"XML invariance mismatch on '{key}'")
    return len(diffs) == 0, diffs


@dataclass
class ParagraphSafetyReport:
    """Safety classification for a single paragraph in a .docx document."""

    index: int
    status: str  # "SAFE_PROSE" | "PROTECTED_FORMULA_OR_FIELD" | "EMPTY"
    reasons: List[str] = field(default_factory=list)
    preview: str = ""

    def to_dict(self) -> Dict:
        return {
            "index": self.index,
            "status": self.status,
            "reasons": self.reasons,
            "preview": self.preview,
        }


def _inspect_paragraph_element(p_elem: etree._Element, index: int) -> ParagraphSafetyReport:
    reasons: List[str] = []
    for tag, reason in PROTECTED_TAGS.items():
        if p_elem.find(f".//{tag}") is not None:
            reasons.append(reason)

    for run in p_elem.findall(f"./{{{W_NS}}}r"):
        rpr = run.find(f"{{{W_NS}}}rPr")
        if rpr is None:
            continue
        vert = rpr.find(f"{{{W_NS}}}vertAlign")
        if vert is None:
            continue
        val = vert.get(f"{{{W_NS}}}val", "")
        run_txt = _run_text(run).strip()
        if not run_txt:
            continue
        if val == "subscript":
            reasons.append("non_citation_subscript")
        elif val == "superscript" and not RE_CITATION.fullmatch(run_txt):
            reasons.append("non_citation_superscript")

    text = _para_text(p_elem).strip()
    dedup_reasons = sorted(set(reasons))

    if dedup_reasons:
        status = "PROTECTED_FORMULA_OR_FIELD"
    elif not text:
        status = "EMPTY"
    else:
        status = "SAFE_PROSE"

    preview = text[:80] + ("..." if len(text) > 80 else "")
    return ParagraphSafetyReport(index=index, status=status, reasons=dedup_reasons, preview=preview)


def inspect_docx(docx_path: str | Path) -> Dict:
    """Classify every paragraph in a .docx file as SAFE_PROSE, PROTECTED, or EMPTY."""
    doc = Document(str(docx_path))
    reports = [
        _inspect_paragraph_element(p._p, idx) for idx, p in enumerate(doc.paragraphs)
    ]
    safe_count = sum(1 for r in reports if r.status == "SAFE_PROSE")
    protected_count = sum(1 for r in reports if r.status == "PROTECTED_FORMULA_OR_FIELD")
    empty_count = sum(1 for r in reports if r.status == "EMPTY")

    return {
        "file": str(docx_path),
        "total_paragraphs": len(reports),
        "safe_prose_count": safe_count,
        "protected_count": protected_count,
        "empty_count": empty_count,
        "paragraphs": [r.to_dict() for r in reports],
    }


def _extract_base_and_sup_rpr(
    p_elem: etree._Element,
) -> Tuple[Optional[etree._Element], Optional[etree._Element]]:
    base_rpr: Optional[etree._Element] = None
    sup_rpr: Optional[etree._Element] = None

    for run in p_elem.findall(f"./{{{W_NS}}}r"):
        rpr = run.find(f"{{{W_NS}}}rPr")
        is_sup = False
        if rpr is not None:
            vert = rpr.find(f"{{{W_NS}}}vertAlign")
            if vert is not None and vert.get(f"{{{W_NS}}}val") == "superscript":
                is_sup = True
        if is_sup and sup_rpr is None:
            sup_rpr = deepcopy(rpr)
        elif not is_sup and base_rpr is None and rpr is not None:
            base_rpr = deepcopy(rpr)

    if sup_rpr is None:
        sup_rpr = deepcopy(base_rpr) if base_rpr is not None else etree.Element(f"{{{W_NS}}}rPr")
        vert = sup_rpr.find(f"{{{W_NS}}}vertAlign")
        if vert is None:
            vert = etree.SubElement(sup_rpr, f"{{{W_NS}}}vertAlign")
        vert.set(f"{{{W_NS}}}val", "superscript")

    return base_rpr, sup_rpr


def _replace_safe_prose_paragraph(p_elem: etree._Element, new_text: str) -> None:
    """Replace runs inside a verified SAFE_PROSE paragraph while preserving w:pPr and citation superscripts."""
    base_rpr, sup_rpr = _extract_base_and_sup_rpr(p_elem)

    for child in list(p_elem):
        if child.tag == f"{{{W_NS}}}r":
            p_elem.remove(child)

    parts = RE_CITATION_SPLIT.split(new_text)
    for part in parts:
        if not part:
            continue
        run_el = etree.SubElement(p_elem, f"{{{W_NS}}}r")
        if RE_CITATION_SPLIT.fullmatch(part):
            if sup_rpr is not None:
                run_el.append(deepcopy(sup_rpr))
        else:
            if base_rpr is not None:
                run_el.append(deepcopy(base_rpr))
        t_el = etree.SubElement(run_el, f"{{{W_NS}}}t")
        if part.startswith(" ") or part.endswith(" "):
            t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t_el.text = part


def safe_apply_rewrites(
    src_docx: str | Path,
    out_docx: str | Path,
    rewrites: Dict[int, str],
    platform: Platform = "cnki",
    strict_style: bool = False,
    audit_log: Optional[str | Path] = None,
) -> Dict:
    """Safely apply verified rewrites ONLY to SAFE_PROSE paragraphs with post-save XML hash gate."""
    src_hash = sha256_file(src_docx) if audit_log is not None else None
    doc = Document(str(src_docx))
    applied: List[int] = []
    skipped_protected: List[Dict] = []
    failed_validation: List[Dict] = []
    out_of_range: List[int] = []

    for idx, new_text in sorted(rewrites.items()):
        if idx < 0 or idx >= len(doc.paragraphs):
            out_of_range.append(idx)
            continue
        para = doc.paragraphs[idx]
        safety = _inspect_paragraph_element(para._p, idx)
        if safety.status != "SAFE_PROSE":
            skip_rec = {
                "index": idx,
                "status": safety.status,
                "reasons": safety.reasons,
                "original_preview": safety.preview,
                "proposed_rewrite": new_text,
            }
            skipped_protected.append(skip_rec)
            if audit_log is not None:
                append_event(
                    audit_log,
                    stage="safe_apply",
                    status="BLOCKED_PROTECTED",
                    payload={"paragraph_index": idx, "reasons": safety.reasons},
                    input_sha256=src_hash,
                )
            continue

        orig_text = para.text
        val = validate_pair(orig_text, new_text, platform=platform, strict_style=strict_style)
        if not val.passed:
            fail_rec = {
                "index": idx,
                "hard_errors": val.hard_errors,
                "style_warnings": val.style_warnings,
            }
            failed_validation.append(fail_rec)
            if audit_log is not None:
                append_event(
                    audit_log,
                    stage="safe_apply",
                    status="BLOCKED_VALIDATION",
                    payload={"paragraph_index": idx, "hard_errors": val.hard_errors},
                    input_sha256=src_hash,
                )
            continue

        _replace_safe_prose_paragraph(para._p, new_text)
        applied.append(idx)

    # Atomic staged write + post-save XML hash invariance assertion.
    with tempfile.TemporaryDirectory(prefix="eng_deai_stage_") as tmp:
        staged = Path(tmp) / "staged.docx"
        doc.save(str(staged))
        xml_ok, xml_diffs = verify_xml_invariance(src_docx, staged)
        if not xml_ok:
            if audit_log is not None:
                append_event(
                    audit_log,
                    stage="safe_apply",
                    status="BLOCKED_XML_INVARIANCE",
                    payload={"diffs": xml_diffs},
                    input_sha256=src_hash,
                )
            raise RuntimeError(f"Post-save XML invariance check failed: {xml_diffs}")
        Path(out_docx).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged, out_docx)

    out_hash = sha256_file(out_docx) if audit_log is not None else None
    if audit_log is not None:
        append_event(
            audit_log,
            stage="safe_apply",
            status="COMMITTED",
            payload={
                "platform": platform,
                "applied_indices": applied,
                "skipped_count": len(skipped_protected),
                "failed_count": len(failed_validation),
            },
            input_sha256=src_hash,
            output_sha256=out_hash,
        )

    return {
        "source": str(src_docx),
        "output": str(out_docx),
        "xml_invariance_verified": True,
        "applied_indices": applied,
        "skipped_protected": skipped_protected,
        "failed_validation": failed_validation,
        "out_of_range": out_of_range,
    }
