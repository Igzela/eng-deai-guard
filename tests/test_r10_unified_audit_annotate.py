"""Adversarial pytest suite for R10 unified crossref HTML evidence & one-command Word review annotation."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from lxml import etree
import pytest

from eng_deai_guard.cli import main as cli_main
from eng_deai_guard.html_evidence_report import (
    build_audit_comments_map,
    collect_full_audit_bundle,
    export_html_evidence_report,
)
from eng_deai_guard.ooxml_comments import read_docx_comments
from eng_deai_guard.ooxml_guard import verify_xml_invariance

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def _build_problematic_bem800_docx(path: Path) -> Path:
    doc = Document()
    doc.add_heading("第 2 章 煤油冷却器设计", level=1)
    doc.add_paragraph("图 2-1 BEM800-0.4/0.3-136-4.5/25-4I 管板排管图")
    # Broken Word ref + dangling Figure 2-9 + XSS payload in prose
    doc.add_paragraph(
        "结构详见图 2-1 与图 2-9，另见错误！未找到引用源。<script>alert('xss')</script>[1]"
    )
    # OMML equation paragraph that MUST stay 100% SHA-256 byte-identical after annotation
    p_eq = doc.add_paragraph("传热方程：")
    omath = etree.SubElement(p_eq._p, f"{{{M_NS}}}oMath")
    mr = etree.SubElement(omath, f"{{{M_NS}}}r")
    mt = etree.SubElement(mr, f"{{{M_NS}}}t")
    mt.text = "Q=K*A*Δtm"

    doc.add_paragraph("参考文献")
    doc.add_paragraph("[1] 国家市场监督管理总局. 热交换器: GB/T 151—2026[S]. 北京: 中国标准出版社, 2026.")
    doc.save(str(path))
    return path


def _build_clean_bem800_docx(path: Path) -> Path:
    doc = Document()
    doc.add_heading("第 2 章 煤油冷却器设计", level=1)
    doc.add_paragraph("图 2-1 BEM800-0.4/0.3-136-4.5/25-4I 管板排管图")
    doc.add_paragraph(
        "按 GB/T 151—2026 布置 392 根 φ25×2.5 mm 的 20# 换热管与 24 块折流板，结构见图 2-1[1]。"
    )
    doc.add_paragraph("参考文献")
    doc.add_paragraph("[1] 国家市场监督管理总局. 热交换器: GB/T 151—2026[S]. 北京: 中国标准出版社, 2026.")
    doc.save(str(path))
    return path


def test_unified_bundle_includes_crossrefs_and_escapes_xss_and_annotates_docx(
    tmp_path: Path,
) -> None:
    src = _build_problematic_bem800_docx(tmp_path / "broken_bem800.docx")
    out_html = tmp_path / "evidence.html"
    out_review = tmp_path / "review_annotated.docx"

    res = export_html_evidence_report(
        src,
        out_html,
        annotate_out=out_review,
    )
    assert res["passed"] is False
    assert res["statuses"]["crossrefs"] == "FAIL"
    assert res["total_errors"] >= 2
    assert res["health_score"] < 100

    html_text = out_html.read_text(encoding="utf-8")
    assert "图/表/公式编号连续性" in html_text
    assert "BROKEN_WORD_REF_FIELD" in html_text
    assert "DANGLING_FIGURE_REF" in html_text
    assert "<script>alert" not in html_text

    # Verify non-destructive Word comments attached & OMML equation 100% SHA-256 identical!
    assert res["annotate_summary"] is not None
    assert res["annotate_summary"]["attached_count"] >= 2
    assert res["annotate_summary"]["xml_invariance_verified"] is True

    inv_ok, diffs = verify_xml_invariance(src, out_review)
    assert inv_ok, f"OMML invariance broken: {diffs}"

    comments = read_docx_comments(out_review)
    assert len(comments) >= 2
    assert any("BROKEN_WORD_REF_FIELD" in c["text"] for c in comments)
    assert any("DANGLING_FIGURE_REF" in c["text"] for c in comments)


def test_clean_docx_annotate_out_zero_comments_and_cli_integration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _build_clean_bem800_docx(tmp_path / "clean.docx")
    out_html = tmp_path / "clean.html"
    out_review = tmp_path / "clean_review.docx"

    bundle = collect_full_audit_bundle(src)
    assert bundle["statuses"]["crossrefs"] == "PASS"
    assert build_audit_comments_map(bundle) == {}

    rc = cli_main(
        [
            "export-report",
            "--docx",
            str(src),
            "--out",
            str(out_html),
            "--annotate-out",
            str(out_review),
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is True
    assert payload["statuses"]["crossrefs"] == "PASS"
    assert payload["annotate_summary"]["attached_count"] == 0
    assert out_review.exists()
