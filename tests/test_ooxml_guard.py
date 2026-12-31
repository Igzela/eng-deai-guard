"""Adversarial pytest suite for eng_deai_guard.ooxml_guard using synthetic OMML/field .docx."""

from pathlib import Path

from docx import Document
from lxml import etree

from eng_deai_guard.ooxml_guard import (
    M_NS,
    W_NS,
    inspect_docx,
    safe_apply_rewrites,
    verify_xml_invariance,
)


def _build_engineering_docx(path: Path) -> Path:
    doc = Document()

    # Paragraph 0: Safe prose with grouped citations [1-3] and [4,5].
    p0 = doc.add_paragraph()
    p0.add_run("煤油冷却器依据 GB/T 151—2026 选用 Q345R 壳体与 24 块折流板")
    r_sup = p0.add_run("[1-3]")
    r_sup.font.superscript = True
    p0.add_run("，满足 4 管程传热要求")
    r_sup2 = p0.add_run("[4,5]")
    r_sup2.font.superscript = True
    p0.add_run("。")

    # Paragraph 1: Contains an inline OMML equation <m:oMath>.
    p1 = doc.add_paragraph("由传热方程可得热负荷 ")
    omath = etree.SubElement(p1._p, f"{{{M_NS}}}oMath")
    mr = etree.SubElement(omath, f"{{{M_NS}}}r")
    mt = etree.SubElement(mr, f"{{{M_NS}}}t")
    mt.text = "Q = K A Δt_m"

    # Paragraph 2: Contains a Word cross-reference field <w:fldChar>.
    p2 = doc.add_paragraph("如表 ")
    r_fld = etree.SubElement(p2._p, f"{{{W_NS}}}r")
    fld = etree.SubElement(r_fld, f"{{{W_NS}}}fldChar")
    fld.set(f"{{{W_NS}}}fldCharType", "begin")
    p2.add_run("2-1 所示，总长 5,690 mm。")

    # Paragraph 3: Contains non-citation physical superscript (m²).
    p3 = doc.add_paragraph("有效换热面积为 136.08 m")
    r_sq = p3.add_run("2")
    r_sq.font.superscript = True
    p3.add_run("。")

    # Paragraph 4: Contains subscript (Re).
    p4 = doc.add_paragraph("管程雷诺数 Re")
    r_sub = p4.add_run("t")
    r_sub.font.subscript = True
    p4.add_run(" 满足湍流要求。")

    doc.save(str(path))
    return path


def test_inspect_docx_classifies_safe_vs_protected_accurately(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "thesis_sample.docx")
    report = inspect_docx(src)

    assert report["total_paragraphs"] == 5
    assert report["safe_prose_count"] == 1
    assert report["protected_count"] == 4

    by_idx = {p["index"]: p for p in report["paragraphs"]}
    assert by_idx[0]["status"] == "SAFE_PROSE"
    assert "omml_inline_equation" in by_idx[1]["reasons"]
    assert "word_field_char" in by_idx[2]["reasons"]
    assert "non_citation_superscript" in by_idx[3]["reasons"]
    assert "non_citation_subscript" in by_idx[4]["reasons"]


def test_safe_apply_never_destroys_omml_or_fields_and_preserves_grouped_superscripts(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "thesis_sample.docx")
    out = tmp_path / "thesis_out.docx"

    rewrites = {
        0: "按 GB/T 151—2026 规定，该煤油冷却器壳体取 Q345R 并配置 24 块折流板[1-3]，可满足 4 管程换热需求[4,5]。",
        1: "试图覆盖 OMML 公式段落，必须被拦截。",
        2: "试图覆盖交叉引用域代码段落，必须被拦截。",
        3: "试图覆盖带物理上标 m2 的段落，必须被拦截。",
    }

    summary = safe_apply_rewrites(src, out, rewrites, platform="cnki", strict_style=True)

    assert summary["applied_indices"] == [0]
    assert summary["xml_invariance_verified"] is True
    assert {item["index"] for item in summary["skipped_protected"]} == {1, 2, 3}
    assert summary["failed_validation"] == []

    # Re-open output .docx and verify XML integrity!
    out_doc = Document(str(out))
    assert "可满足 4 管程换热需求[4,5]。" in out_doc.paragraphs[0].text
    sup_texts = [
        r.text for r in out_doc.paragraphs[0].runs if r.font.superscript
    ]
    assert sup_texts == ["[1-3]", "[4,5]"]
    assert out_doc.paragraphs[1]._p.find(f".//{{{M_NS}}}oMath") is not None
    assert out_doc.paragraphs[2]._p.find(f".//{{{W_NS}}}fldChar") is not None


def test_safe_apply_blocks_prose_rewrite_that_corrupts_engineering_numbers(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "thesis_sample.docx")
    out = tmp_path / "thesis_blocked.docx"

    bad_rewrites = {
        0: "按 GB/T 151—2026 规定，该煤油冷却器壳体取 Q345R 并配置 20 块折流板[1-3]，可满足 4 管程换热需求[4,5]。",
    }
    summary = safe_apply_rewrites(src, out, bad_rewrites, platform="cnki")
    assert summary["applied_indices"] == []
    assert len(summary["failed_validation"]) == 1

    out_doc = Document(str(out))
    assert "24 块折流板" in out_doc.paragraphs[0].text


def test_verify_xml_invariance_catches_omml_tampering(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "orig.docx")
    tampered = tmp_path / "tampered.docx"

    doc = Document(str(src))
    # Simulate an unsafe script stripping <m:oMath> from paragraph 1.
    omath = doc.paragraphs[1]._p.find(f".//{{{M_NS}}}oMath")
    assert omath is not None
    doc.paragraphs[1]._p.remove(omath)
    doc.save(str(tampered))

    ok, diffs = verify_xml_invariance(src, tampered)
    assert ok is False
    assert any("omath_hashes" in d for d in diffs)
