"""Adversarial pytest suite for eng_deai_guard.citation_audit (GB/T 7714 & textbook ban)."""

from pathlib import Path

from docx import Document

from eng_deai_guard.citation_audit import audit_citations_docx, expand_citation_group


def _build_citation_docx(
    path: Path,
    *,
    include_dangling: bool = False,
    include_orphan: bool = False,
    include_textbook: bool = False,
) -> Path:
    doc = Document()
    p1 = doc.add_paragraph("煤油冷却器壳体与换热管依据现行标准进行设计校核")
    r_sup1 = p1.add_run("[1-3]")
    r_sup1.font.superscript = True
    p1.add_run("，并结合最新强化传热研究优化折流板布置")
    r_sup2 = p1.add_run("[4,5]" if not include_dangling else "[4,5,9]")
    r_sup2.font.superscript = True
    p1.add_run("。")

    doc.add_heading("参考文献", level=1)
    doc.add_paragraph("[1] 全国锅炉压力容器标准化技术委员会. 压力容器: GB/T 150.1~150.4—2024[S]. 北京: 中国标准出版社, 2024.")
    doc.add_paragraph("[2] 全国锅炉压力容器标准化技术委员会. 热交换器: GB/T 151—2026[S]. 北京: 中国标准出版社, 2026.")
    doc.add_paragraph("[3] Li X, Zhang Y, Wang Z, et al. Thermal-hydraulic optimization of shell-and-tube kerosene coolers[J]. Energies, 2025, 18(18): 4955.")
    if include_textbook:
        doc.add_paragraph("[4] 郑津洋, 桑芝富. 过程设备设计[M]. 北京: 化学工业出版社, 2021.")
    else:
        doc.add_paragraph("[4] 陈明, 刘强. 单弓形折流板换热器壳程压降数值模拟研究[J]. 压力容器, 2024, 41(6): 12-19.")
    # Test wrapped continuation line on entry [5]
    doc.add_paragraph("[5] Wang H, Chen L. Fouling resistance modeling for refinery heat exchangers[PP].")
    doc.add_paragraph("Preprints, 2026: 2026050123.")

    if include_orphan:
        doc.add_paragraph("[6] 赵刚. 固定管板换热器管板应力有限元分析[D]. 长沙: 长沙理工大学, 2024.")

    doc.save(str(path))
    return path


def test_expand_citation_group_handles_ranges_and_catches_reversed():
    ids, errs = expand_citation_group("1-3, 5, 7–8")
    assert ids == [1, 2, 3, 5, 7, 8]
    assert errs == []

    bad_ids, bad_errs = expand_citation_group("5-2")
    assert bad_ids == []
    assert any("倒序" in e for e in bad_errs)


def test_citation_audit_passes_clean_gbt7714_2025_thesis(tmp_path: Path):
    p = _build_citation_docx(tmp_path / "clean_refs.docx")
    res = audit_citations_docx(p, std="2025", ban_textbooks=True, expected_count=5)
    assert res["passed"] is True
    assert res["bibliography_count"] == 5
    assert res["body_cited_count"] == 5
    assert res["dangling_citations"] == []
    assert res["orphan_references"] == []
    assert res["textbook_violations"] == []


def test_citation_audit_catches_dangling_orphan_textbook_and_count_mismatch(tmp_path: Path):
    p = _build_citation_docx(
        tmp_path / "bad_refs.docx",
        include_dangling=True,
        include_orphan=True,
        include_textbook=True,
    )
    res = audit_citations_docx(p, std="2025", ban_textbooks=True, expected_count=34)
    assert res["passed"] is False
    assert res["dangling_citations"] == [9]
    assert res["orphan_references"] == [6]
    assert res["textbook_violations"] == [4]
    rules = {f["rule"] for f in res["findings"]}
    assert "DANGLING_CITATION" in rules
    assert "ORPHAN_REFERENCE" in rules
    assert "TEXTBOOK_BAN_VIOLATION" in rules
    assert "EXPECTED_REF_COUNT_MISMATCH" in rules
