"""Adversarial unit & integration tests for eng_deai_guard.bilingual_audit (R06)."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document

from eng_deai_guard.bilingual_audit import (
    audit_bilingual_pair,
    extract_abstracts_from_docx,
    lint_en_abstract,
    load_glossary,
)
from eng_deai_guard.cli import main


BEM800_ZH_ABSTRACT = (
    "针对年产198000吨煤油冷却器的设计要求，本文依据GB/T 150.1~150.4—2024、GB/T 151—2026与TSG 21，"
    "完成了BEM800-0.4/0.3-136-4.5/25-4I固定管板式换热器的热力计算与强度校核。"
    "设备设计热负荷为1,541.66 kW，壳体采用Q345R并配EHA800×10椭圆封头，"
    "内置392根φ25×2.5 mm、长4,500 mm的20#换热管，采用4管程与24块弓形折流板。"
    "校核结果表明，总传热系数为448.6 W/(m²·K)，实际传热面积为136.08 m²，面积裕度为+28.46%，"
    "管程与壳程压降分别为33.46 kPa与10.30 kPa，壁温差43.21 ℃小于50 ℃，无需膨胀节[1-3]。"
)

BEM800_EN_ABSTRACT_CLEAN = (
    "To meet the process duty of a 198000 t/a kerosene cooler, this thesis completes the thermal calculation "
    "and strength check of a BEM800-0.4/0.3-136-4.5/25-4I fixed tubesheet heat exchanger in accordance with "
    "GB/T 150.1~150.4-2024, GB/T 151-2026, and TSG 21. "
    "The design heat duty is 1541.66 kW. The shell uses Q345R steel with EHA800×10 ellipsoidal heads "
    "and houses 392 20# heat exchange tubes (25×2.5 mm, 4500 mm long) arranged in four tube passes with "
    "24 segmental baffles. Verification gives an overall heat transfer coefficient of 448.6 W/(m²·K), "
    "an actual heat transfer area of 136.08 m² with a +28.46% area margin, tube-side and shell-side "
    "pressure drops of 33.46 kPa and 10.30 kPa, and a wall temperature difference of 43.21 °C (< 50 °C), "
    "requiring no expansion joint [1-3]."
)


def test_bem800_bilingual_clean_pair_passes():
    res = audit_bilingual_pair(BEM800_ZH_ABSTRACT, BEM800_EN_ABSTRACT_CLEAN, strict_glossary=True)
    assert res["passed"] is True, f"Expected clean BEM800 pair to pass, got errors: {res['errors']}"
    assert res["summary"]["error_count"] == 0
    assert res["summary"]["glossary_missed"] == 0
    assert res["summary"]["glossary_matched"] >= 10


def test_bilingual_catches_numerical_and_unit_drift():
    bad_en = BEM800_EN_ABSTRACT_CLEAN.replace("1541.66 kW", "1541.6 kW").replace("33.46 kPa", "33.46 MPa")
    res = audit_bilingual_pair(BEM800_ZH_ABSTRACT, bad_en)
    assert res["passed"] is False
    codes = {e["code"] for e in res["errors"]}
    assert "MISSING_NUMBERS_IN_EN" in codes
    assert "EXTRA_NUMBERS_IN_EN" in codes


def test_bilingual_catches_standard_and_model_corruption():
    bad_en = BEM800_EN_ABSTRACT_CLEAN.replace("GB/T 151-2026", "GB/T 151-2014").replace(
        "BEM800-0.4/0.3-136-4.5/25-4I", "BEM800-0.4/0.3-136-4.5/25-2I"
    )
    res = audit_bilingual_pair(BEM800_ZH_ABSTRACT, bad_en)
    assert res["passed"] is False
    codes = {e["code"] for e in res["errors"]}
    assert "MISSING_STANDARDS_IN_EN" in codes
    assert "MISSING_MODELS_IN_EN" in codes


def test_bilingual_fullwidth_and_scientific_notation_parity():
    zh = "壳程雷诺数为１．２×１０^４，设计热负荷为１，５４１．６６ kW，污垢热阻为０．０００２ m²·K/W。"
    en = "The shell-side Reynolds number is 1.2e4, the heat duty is 1541.66 kW, and the fouling resistance is 0.0002 m2·K/W."
    res = audit_bilingual_pair(zh, en)
    assert res["passed"] is True, f"Fullwidth/sci-notation should match cleanly, got: {res['errors']}"


def test_bilingual_glossary_drift_and_strict_escalation():
    zh = "本设计采用弓形折流板与固定管板式换热器结构，并校核污垢热阻与压降。"
    en_drifted = "This design adopts curved deflectors and a rigid plate exchanger, checking dirt impedance and pressure drop."
    res_warn = audit_bilingual_pair(zh, en_drifted, strict_glossary=False)
    assert res_warn["passed"] is True
    assert any(w["code"] == "GLOSSARY_TERM_DRIFT" for w in res_warn["warnings"])

    res_strict = audit_bilingual_pair(zh, en_drifted, strict_glossary=True)
    assert res_strict["passed"] is False
    assert any(e["code"] == "GLOSSARY_TERM_DRIFT" for e in res_strict["errors"])


def test_bilingual_catches_cjk_residue_in_english():
    en_with_residue = BEM800_EN_ABSTRACT_CLEAN + " (见表3结果)"
    res = audit_bilingual_pair(BEM800_ZH_ABSTRACT, en_with_residue)
    assert res["passed"] is False
    assert any(e["code"] == "CJK_RESIDUE_IN_EN" for e in res["errors"])


def test_custom_glossary_json_override(tmp_path: Path):
    custom = tmp_path / "custom_glossary.json"
    custom.write_text(
        json.dumps({"螺旋折流板": "helical baffle; continuous helical baffle"}, ensure_ascii=False),
        encoding="utf-8",
    )
    gloss = load_glossary(custom)
    assert "helical baffle" in gloss["螺旋折流板"]
    res = audit_bilingual_pair(
        "本文对比了螺旋折流板换热器（Li et al., Energies 2025）的压降特性。",
        "This paper compares the pressure drop of a helical baffle heat exchanger (Li et al., Energies 2025).",
        glossary=gloss,
        strict_glossary=True,
    )
    assert res["passed"] is True


def test_lint_en_abstract_abstains_on_short_text():
    short = "This thesis designs a BEM800 kerosene cooler with 1541.66 kW heat duty and 24 baffles."
    res = lint_en_abstract(short, min_words=100)
    assert res["status"] == "ABSTAIN_TOO_SHORT"
    assert res["passed"] is True


def test_lint_en_abstract_flags_slop_and_passes_plain_engineering_english():
    slop_abstract = (
        "In the realm of modern chemical engineering, this study delves into the multifaceted design of a "
        "kerosene cooler, thereby highlighting the paramount importance of thermal efficiency. "
        "The fixed tubesheet heat exchanger serves as a crucial cornerstone for industrial heat recovery, "
        "ultimately showcasing an unprecedented balance between heat transfer and pressure drop. "
        "Moreover, it is worth noting that the meticulous arrangement of 24 baffles plays a pivotal role "
        "in fostering fluid turbulence, thus underscoring the holistic advantages of the proposed structure. "
        "Furthermore, the comprehensive verification adds no doubt to the mechanical integrity under GB/T 151-2026, "
        "paving the way for groundbreaking advancements in process equipment design. "
        "Additionally, the intricate optimization not merely reduces fouling, but also provides a deeper "
        "understanding of shell-side flow distribution, thereby enhancing operational reliability."
    )
    res_slop = lint_en_abstract(slop_abstract, min_words=100, gate_score=25.0)
    assert res_slop["passed"] is False
    assert res_slop["status"] == "FLAGGED_FORMULAIC_PROSE"
    codes = {f["code"] for f in res_slop["findings"]}
    assert "SUPERFICIAL_ING_CLAUSE" in codes
    assert "COPULA_AVOIDANCE" in codes
    assert "EXPOSITION_TROPE" in codes
    assert "EXCESS_STYLE_WORD" in codes

    plain_abstract = (
        "This thesis designs a fixed tubesheet kerosene cooler (BEM800-0.4/0.3-136-4.5/25-4I) for an annual "
        "capacity of 198000 t/a according to GB/T 150.1~150.4-2024, GB/T 151-2026, and TSG 21. "
        "Process heat balance gives a design heat duty of 1541.66 kW. The shell cylinder is made of Q345R "
        "plate with EHA800×10 ellipsoidal heads. Inside the shell, 392 seamless 20# carbon steel tubes "
        "(25×2.5 mm, 4500 mm length) are arranged in four tube passes with 24 segmental baffles. "
        "Thermal calculation yields an overall heat transfer coefficient of 448.6 W/(m²·K) and an actual "
        "heat transfer area of 136.08 m², giving an area margin of +28.46%. Tube-side and shell-side "
        "pressure drops are 33.46 kPa and 10.30 kPa, both within allowable limits. "
        "Mechanical strength checks confirm wall thickness adequacy, and the calculated wall temperature "
        "difference is 43.21 °C (< 50 °C), so no expansion joint is required."
    )
    res_plain = lint_en_abstract(plain_abstract, min_words=100, gate_score=25.0)
    assert res_plain["passed"] is True, f"Plain engineering abstract should pass, got: {res_plain}"


def test_docx_abstract_extraction_and_cli_integration(tmp_path: Path):
    doc = Document()
    doc.add_paragraph("摘  要")
    doc.add_paragraph(BEM800_ZH_ABSTRACT)
    doc.add_paragraph("关键词：煤油冷却器；固定管板式换热器")
    doc.add_paragraph("Abstract")
    doc.add_paragraph(BEM800_EN_ABSTRACT_CLEAN)
    doc.add_paragraph("Keywords: kerosene cooler; fixed tubesheet heat exchanger")
    docx_path = tmp_path / "thesis_abstracts.docx"
    doc.save(str(docx_path))

    zh, en = extract_abstracts_from_docx(docx_path)
    assert "BEM800-0.4/0.3-136-4.5/25-4I" in zh
    assert "1541.66 kW" in en

    rc_bi = main(["audit-bilingual", "--docx", str(docx_path), "--strict-glossary"])
    assert rc_bi == 0

    rc_en = main(["lint-en-abstract", "--docx", str(docx_path), "--min-words", "80"])
    assert rc_en == 0
