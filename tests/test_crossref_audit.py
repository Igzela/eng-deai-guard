"""Adversarial unit tests for eng_deai_guard.crossref_audit (R08 staged)."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from eng_deai_guard.crossref_audit import audit_crossrefs_docx, detect_internal_repetition


def test_clean_bem800_crossrefs_pass(tmp_path: Path):
    doc = Document()
    doc.add_paragraph("由图 2-1 可知，BEM800-0.4/0.3-136-4.5/25-4I 壳程流体呈折流流动。")
    doc.add_paragraph("图 2-1 煤油冷却器结构示意图")
    doc.add_paragraph("主要物性参数见表 2-1，传热负荷由式(2-1)计算。")
    doc.add_paragraph("表 2-1 煤油与循环水物性参数")
    doc.add_paragraph("Q = K · A · Δt_m    (2-1)")
    p = tmp_path / "clean_crossref.docx"
    doc.save(str(p))

    res = audit_crossrefs_docx(p)
    assert res["passed"] is True
    assert res["error_count"] == 0
    assert res["warning_count"] == 0
    assert res["summary"]["figures_defined"] == 1
    assert res["summary"]["tables_defined"] == 1
    assert res["summary"]["equations_defined"] == 1


def test_catches_broken_word_ref_dangling_and_duplicate_captions(tmp_path: Path):
    doc = Document()
    doc.add_paragraph("如图 3-9 所示，折流板间距满足 GB/T 151—2026 要求。")
    doc.add_paragraph("详见错误!未找到引用源。中的壁温差校核结果。")
    doc.add_paragraph("图 3-1 折流板排布图")
    doc.add_paragraph("图 3-1 折流板重复标题")
    doc.add_paragraph("图 3-3 跳号管板图")
    p = tmp_path / "broken_crossref.docx"
    doc.save(str(p))

    res = audit_crossrefs_docx(p)
    assert res["passed"] is False
    codes = {f["code"] for f in res["findings"]}
    assert "BROKEN_WORD_REF_FIELD" in codes
    assert "DANGLING_FIGURE_REF" in codes
    assert "DUPLICATE_FIGURE_CAPTION" in codes
    assert "FIGURE_NUMBERING_GAP_OR_ORDER" in codes


def test_detect_internal_exact_and_near_repetition():
    paras = [
        "本设计依据GB/T 151—2026完成固定管板式煤油冷却器的热力计算与结构强度校核。",
        "壳体采用Q345R钢板并配EHA800×10椭圆封头，内置392根φ25×2.5 mm的20#换热管。",
        "本设计依据GB/T 151—2026完成固定管板式煤油冷却器的热力计算与结构强度校核。",
        "本设计依据GB/T 151—2026完成了固定管板式煤油冷却器的热力计算与结构强度校核工作。",
    ]
    hits = detect_internal_repetition(paras, min_chars=20, jaccard_threshold=0.75)
    codes = {h["code"] for h in hits}
    assert "INTERNAL_EXACT_REPETITION" in codes
    assert "INTERNAL_NEAR_REPETITION" in codes
