"""Adversarial unit & integration tests for eng_deai_guard.html_evidence_report (R07)."""

from __future__ import annotations

import json
from pathlib import Path
import re

from docx import Document
from docx.oxml import parse_xml

from eng_deai_guard.cli import main
from eng_deai_guard.html_evidence_report import (
    compute_health_score,
    export_html_evidence_report,
)
from eng_deai_guard.provenance import append_event


OMML_XML = (
    '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
    '<m:r><m:t>Q=K·A·Δt_m</m:t></m:r>'
    '</m:oMath>'
)


def _build_bem800_thesis(path: Path, *, inject_table_error: bool = False, inject_xss: bool = False) -> None:
    doc = Document()
    doc.add_paragraph("摘  要")
    doc.add_paragraph(
        "本文依据GB/T 150.1~150.4—2024、GB/T 151—2026与TSG 21，完成BEM800-0.4/0.3-136-4.5/25-4I"
        "固定管板式换热器煤油冷却器设计，设计热负荷为1,541.66 kW，壳体Q345R，封头EHA800×10，"
        "392根φ25×2.5 mm长4,500 mm 20#换热管，4管程，24块弓形折流板，总传热系数448.6 W/(m²·K)，"
        "实际传热面积136.08 m²，面积裕度+28.46%，压降33.46 kPa/10.30 kPa，壁温差43.21 ℃<50 ℃，无需膨胀节[1]。"
    )
    doc.add_paragraph("关键词：煤油冷却器；固定管板式换热器")
    doc.add_paragraph("Abstract")
    doc.add_paragraph(
        "According to GB/T 150.1~150.4-2024, GB/T 151-2026, and TSG 21, this thesis designs a "
        "BEM800-0.4/0.3-136-4.5/25-4I fixed tubesheet heat exchanger kerosene cooler with a heat duty "
        "of 1541.66 kW, Q345R shell, EHA800×10 head, 392 20# heat exchange tubes (25×2.5 mm, 4500 mm), "
        "four tube passes, and 24 segmental baffles. The overall heat transfer coefficient is 448.6 W/(m²·K), "
        "actual heat transfer area is 136.08 m² with +28.46% area margin, pressure drops are 33.46 kPa and "
        "10.30 kPa, and wall temperature difference is 43.21 °C (< 50 °C), requiring no expansion joint [1]."
    )
    doc.add_paragraph("Keywords: kerosene cooler; fixed tubesheet heat exchanger")

    # Body paragraph with OMML formula (must be classified PROTECTED)
    p_eq = doc.add_paragraph("传热基本方程如下：")
    p_eq._p.append(parse_xml(OMML_XML))

    # Prose matching table
    prose_text = "经热力校核，设备设计热负荷为1541.66 kW，实际传热面积为136.08 m²，管程压降为33.46 kPa。"
    if inject_xss:
        prose_text += ' <script>alert("xss")</script> " onerror="evil()'
    doc.add_paragraph(prose_text)

    # Parameter table
    tbl = doc.add_table(rows=3, cols=3)
    tbl.cell(0, 0).text = "参数名称"
    tbl.cell(0, 1).text = "数值"
    tbl.cell(0, 2).text = "单位"
    tbl.cell(1, 0).text = "设计热负荷"
    tbl.cell(1, 1).text = "1541.66"
    tbl.cell(1, 2).text = "kW"
    tbl.cell(2, 0).text = "实际传热面积"
    tbl.cell(2, 1).text = "139.99" if inject_table_error else "136.08"
    tbl.cell(2, 2).text = "m²"

    doc.add_paragraph("参考文献")
    doc.add_paragraph("[1] Li X, Wang Y. Thermal performance of shell-and-tube heat exchangers[J]. Energies, 2025, 18(18): 4955.")
    doc.save(str(path))


def test_health_score_formula_is_deterministic_and_clamped():
    assert compute_health_score(error_count=0, warning_count=0) == 100
    assert compute_health_score(error_count=2, warning_count=3) == 61
    assert compute_health_score(error_count=10, warning_count=10) == 0


def test_export_clean_bem800_html_report_zero_network_and_not_measured_layer2(tmp_path: Path):
    thesis = tmp_path / "bem800_clean.docx"
    out_html = tmp_path / "report.html"
    _build_bem800_thesis(thesis)

    summary = export_html_evidence_report(thesis, out_html, expected_ref_count=1)
    assert summary["passed"] is True
    assert summary["total_errors"] == 0
    assert summary["statuses"]["layer2_official_canary"] == "NOT_MEASURED"
    assert summary["statuses"]["provenance_chain"] == "NOT_MEASURED"
    assert len(summary["html_sha256"]) == 64

    html_text = out_html.read_text(encoding="utf-8")
    # Enforced zero-network & zero-JS invariants (gemma-witness pattern)
    assert "http://" not in html_text
    assert "https://" not in html_text
    assert "fetch(" not in html_text
    assert "XMLHttpRequest" not in html_text
    assert "importScripts" not in html_text
    assert "<script" not in html_text.lower()
    # Print readiness & honesty notice
    assert "@media print" in html_text
    assert "@page" in html_text
    assert "NOT_MEASURED" in html_text
    assert "Verification Scope" in html_text


def test_export_report_escapes_xss_payloads_strictly(tmp_path: Path):
    before = tmp_path / "before.docx"
    after = tmp_path / "after.docx"
    out_html = tmp_path / "xss_safe.html"
    _build_bem800_thesis(before)
    _build_bem800_thesis(after, inject_xss=True)

    export_html_evidence_report(after, out_html, before_docx=before)
    html_text = out_html.read_text(encoding="utf-8")
    assert '<script>alert("xss")</script>' not in html_text
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_text
    assert 'onerror="evil()' not in html_text


def test_export_report_with_diff_provenance_and_canary_json(tmp_path: Path):
    before = tmp_path / "before.docx"
    after = tmp_path / "after.docx"
    ledger = tmp_path / "audit.jsonl"
    canary = tmp_path / "canary.json"
    out_html = tmp_path / "full_bundle.html"

    _build_bem800_thesis(before)
    _build_bem800_thesis(after)
    # Modify one prose paragraph slightly to trigger side-by-side diff
    doc = Document(str(after))
    for p in doc.paragraphs:
        if "经热力校核" in p.text:
            p.text = "热力计算表明，该设备设计热负荷为1541.66 kW，实际传热面积为136.08 m²，管程压降为33.46 kPa。"
    doc.save(str(after))

    append_event(ledger, stage="SAFE_APPLY_COMMIT", status="PASS", payload={"applied": 1, "blocked": 0})
    canary.write_text(
        json.dumps({"turn_black_rate": "82.5%", "flagged_char_delta": -1420}, ensure_ascii=False),
        encoding="utf-8",
    )

    summary = export_html_evidence_report(
        after,
        out_html,
        before_docx=before,
        audit_log=ledger,
        canary_json=canary,
        expected_ref_count=1,
    )
    assert summary["passed"] is True
    assert summary["statuses"]["provenance_chain"] == "PASS"
    assert summary["statuses"]["layer2_official_canary"] == "MEASURED"

    html_text = out_html.read_text(encoding="utf-8")
    assert "82.5%" in html_text
    assert "<del>" in html_text and "<ins>" in html_text
    assert "audit.jsonl" in html_text
    assert "before.docx" in html_text


def test_export_report_cli_fails_on_table_conflict_and_passes_on_clean(tmp_path: Path):
    bad_thesis = tmp_path / "bad_table.docx"
    out_bad = tmp_path / "bad.html"
    _build_bem800_thesis(bad_thesis, inject_table_error=True)

    rc_bad = main(["export-report", "--docx", str(bad_thesis), "--out", str(out_bad)])
    assert rc_bad == 1
    assert out_bad.exists()
    assert "FAIL" in out_bad.read_text(encoding="utf-8")

    good_thesis = tmp_path / "good.docx"
    out_good = tmp_path / "good.html"
    _build_bem800_thesis(good_thesis)
    rc_good = main(["export-report", "--docx", str(good_thesis), "--out", str(out_good), "--expected-count", "1"])
    assert rc_good == 0


def test_reproducible_timestamp_via_source_date_epoch(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1798704000")
    thesis = tmp_path / "repro.docx"
    h1 = tmp_path / "r1.html"
    h2 = tmp_path / "r2.html"
    _build_bem800_thesis(thesis)
    s1 = export_html_evidence_report(thesis, h1)
    s2 = export_html_evidence_report(thesis, h2)
    assert s1["html_sha256"] == s2["html_sha256"]
    assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC", h1.read_text(encoding="utf-8"))
