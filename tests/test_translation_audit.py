"""Tests for R11 EN->ZH foreign-paper translation auditor (translation_audit.py)."""

from __future__ import annotations

import json
from pathlib import Path
from docx import Document
from lxml import etree

from eng_deai_guard.cli import main as cli_main
from eng_deai_guard.ooxml_comments import read_docx_comments
from eng_deai_guard.ooxml_guard import verify_xml_invariance
from eng_deai_guard.translation_audit import (
    audit_translation_docx,
    audit_translation_pair,
    detect_translationese_zh,
)

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def _add_omml_equation(paragraph) -> None:
    omath = etree.SubElement(paragraph._p, f"{{{OMML_NS}}}oMath")
    r = etree.SubElement(omath, f"{{{OMML_NS}}}r")
    t = etree.SubElement(r, f"{{{OMML_NS}}}t")
    t.text = "Nu = 0.023 Re^0.8 Pr^0.4"


def test_clean_energies_translation_passes():
    en_paras = [
        (
            "In this study, a shell-and-tube heat exchanger with 24 segmental baffles "
            "and a heat transfer area of 136.08 m² was analyzed under a heat duty of "
            "1,541.66 kW [1, 2]. As shown in Fig. 2.1, the overall heat transfer coefficient "
            "reached 448.6 W/(m²·K) with a shell-side pressure drop of 10.30 kPa."
        ),
        (
            "The fouling resistance on the tube-side was maintained below 0.0002 m²·K/W "
            "according to GB/T 151-2026 [3]. Eq. (4) evaluates the Nusselt number across "
            "four tube passes."
        ),
    ]
    zh_paras = [
        (
            "本研究对配置 24 块弓形折流板、传热面积为 136.08 m² 的管壳式换热器开展热负荷 "
            "1,541.66 kW 工况分析 [1, 2]。如图 2-1 所示，总传热系数达 448.6 W/(m²·K)，"
            "壳程压降为 10.30 kPa。"
        ),
        (
            "依据 GB/T 151—2026，管程污垢热阻控制在 0.0002 m²·K/W 以下 [3]。"
            "式（4）用于计算 4 管程下的努塞尔数。"
        ),
    ]
    res = audit_translation_pair(en_paras, zh_paras)
    assert res["passed"] is True
    assert res["error_count"] == 0
    assert res["translationese_hits"] == 0
    assert res["term_inconsistencies"] == []


def test_catches_numeric_unit_citation_and_fig_drift():
    en_paras = [
        "Fig. 3 shows that the pressure drop increased from 10.30 kPa to 33.46 kPa [5]."
    ]
    zh_paras = [
        "图 4 表明，压降由 10.30 MPa 升至 33.40 kPa。"
    ]
    res = audit_translation_pair(en_paras, zh_paras)
    assert res["passed"] is False
    codes = {e["code"] for e in res["paragraphs"][0]["errors"]}
    assert "MISSING_CITATIONS_IN_ZH" in codes
    assert "MISSING_NUMBERS_IN_ZH" in codes
    assert "EXTRA_NUMBERS_IN_ZH" in codes
    assert "EXTRA_UNITS_IN_ZH" in codes
    assert "MISSING_FIGURES_REF_IN_ZH" in codes
    assert "EXTRA_FIGURES_REF_IN_ZH" in codes


def test_catches_mistranslation_and_cross_paragraph_inconsistency():
    en_paras = [
        "The shell-and-tube heat exchanger uses helical baffles to reduce fouling resistance.",
        "In the shell-and-tube heat exchanger, segmental baffles enhance heat transfer.",
    ]
    zh_paras = [
        "该管壳式换热器采用螺旋挡板以降低污垢阻力。",
        "在壳管式换热器中，弓形折流板强化了传热。",
    ]
    res = audit_translation_pair(en_paras, zh_paras)
    assert res["passed"] is False
    p0_errors = res["paragraphs"][0]["errors"]
    mistrans = [e for e in p0_errors if e["code"] == "GLOSSARY_MISTRANSLATION"]
    assert len(mistrans) == 2
    assert {e["en_term"] for e in mistrans} == {"helical baffle", "fouling resistance"}

    # Cross-paragraph inconsistency: 管壳式换热器 vs 壳管式换热器
    assert len(res["term_inconsistencies"]) == 1
    assert res["term_inconsistencies"][0]["en_term"] == "shell-and-tube heat exchanger"


def test_detect_translationese_zh_and_halfwidth_punct():
    sample = (
        "为了实现这一目标，它被发现当雷诺数增大到一定数值的时候，壳程的流体的湍流的强度的提升"
        "导致了压降的增加, 这被广泛应用于换热器设计。"
    )
    res = detect_translationese_zh(sample)
    codes = {f["code"] for f in res["findings"]}
    assert "PASSIVE_TRANSLATIONESE" in codes
    assert "CALQUE_CONNECTOR" in codes
    assert "NOMINALIZATION_CALQUE" in codes
    assert "WHEN_CALQUE" in codes
    assert "EXCESSIVE_DE_CHAIN" in codes
    assert "HALFWIDTH_PUNCT_IN_ZH" in codes


def test_audit_translation_docx_annotate_preserves_omml(tmp_path: Path):
    en_txt = tmp_path / "source_en.txt"
    en_txt.write_text(
        "The segmental baffle spacing affects pressure drop (33.46 kPa) [1].\n\n"
        "Eq. (1) defines the Nusselt number for the tube-side flow.\n",
        encoding="utf-8",
    )

    zh_docx = tmp_path / "trans_zh.docx"
    doc = Document()
    doc.add_paragraph("为了实现这一目标，分段挡板间距影响压降（33.40 kPa）。")
    p_eq = doc.add_paragraph("式（1）定义了管程流动的努塞尔数：")
    _add_omml_equation(p_eq)
    doc.save(str(zh_docx))

    out_review = tmp_path / "trans_zh_review.docx"
    res = audit_translation_docx(en_txt, zh_docx, annotate_out=out_review)

    assert res["passed"] is False
    assert out_review.exists()
    assert res["annotated_docx"]["xml_invariance_verified"] is True
    inv_ok, inv_diffs = verify_xml_invariance(zh_docx, out_review)
    assert inv_ok is True
    assert inv_diffs == []

    comments = read_docx_comments(out_review)
    assert len(comments) >= 1
    combined_text = "\n".join(c["text"] for c in comments)
    assert "GLOSSARY_MISTRANSLATION" in combined_text
    assert "MISSING_NUMBERS_IN_ZH" in combined_text
    assert "CALQUE_CONNECTOR" in combined_text


def test_cli_audit_translation_exit_codes(tmp_path: Path, capsys):
    en_ok = tmp_path / "ok_en.txt"
    zh_ok = tmp_path / "ok_zh.txt"
    en_ok.write_text("The kerosene cooler has 392 tubes and 24 baffles [1].\n", encoding="utf-8")
    zh_ok.write_text("该煤油冷却器配置 392 根换热管与 24 块折流板 [1]。\n", encoding="utf-8")

    rc_ok = cli_main(["audit-translation", "--en", str(en_ok), "--zh", str(zh_ok)])
    assert rc_ok == 0
    payload_ok = json.loads(capsys.readouterr().out)
    assert payload_ok["passed"] is True

    zh_bad = tmp_path / "bad_zh.txt"
    zh_bad.write_text("该煤油冷却器配置 390 根换热管与 24 块挡板。\n", encoding="utf-8")
    rc_bad = cli_main(["audit-translation", "--en", str(en_ok), "--zh", str(zh_bad)])
    assert rc_bad == 1
    payload_bad = json.loads(capsys.readouterr().out)
    assert payload_bad["passed"] is False
