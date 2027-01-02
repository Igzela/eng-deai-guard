"""Tests for R12 CVE-gated PDF red/orange span extraction in safe_report_parser.py."""

from __future__ import annotations

import json
from pathlib import Path
import zipfile

from docx import Document
import pytest
from reportlab.pdfgen import canvas

from eng_deai_guard.canary_and_align import align_report_to_docx, compare_canary_reports
from eng_deai_guard.cli import main as cli_main
from eng_deai_guard.safe_report_parser import (
    MIN_SAFE_PDFMINER_VERSION,
    UnsafeArchiveError,
    check_pdfminer_version,
    classify_highlight_rgb,
    parse_pdf_report,
    parse_report_path,
)


def _make_cnki_like_pdf(pdf_path: Path, *, red_text: str, orange_text: str, bg_pink_text: str, bg_amber_text: str) -> None:
    c = canvas.Canvas(str(pdf_path))
    # Normal black text (must NOT be flagged)
    c.setFillColorRGB(0.0, 0.0, 0.0)
    c.drawString(40, 760, "BEM800-0.4/0.3-136-4.5/25-4I normal engineering baseline text.")
    # Foreground red text (CNKI high-risk)
    c.setFillColorRGB(0.85, 0.08, 0.08)
    c.drawString(40, 725, red_text)
    # Foreground orange text (CNKI/CQVIP medium-risk)
    c.setFillColorRGB(0.95, 0.50, 0.05)
    c.drawString(40, 690, orange_text)
    # Pink background highlight rectangle + black text
    c.setFillColorRGB(1.0, 0.82, 0.82)
    c.rect(38, 650, 460, 18, stroke=0, fill=1)
    c.setFillColorRGB(0.0, 0.0, 0.0)
    c.drawString(40, 655, bg_pink_text)
    # Amber/light-orange background highlight rectangle + black text
    c.setFillColorRGB(1.0, 0.90, 0.70)
    c.rect(38, 615, 460, 18, stroke=0, fill=1)
    c.setFillColorRGB(0.0, 0.0, 0.0)
    c.drawString(40, 620, bg_amber_text)
    c.save()


def test_pdfminer_cve_version_gate():
    assert check_pdfminer_version("20251230") == 20251230
    assert check_pdfminer_version("20260107+dfsg-1") == 20260107
    assert MIN_SAFE_PDFMINER_VERSION == 20251230
    with pytest.raises(UnsafeArchiveError, match="CVE-2025-64512"):
        check_pdfminer_version("20251107")
    with pytest.raises(UnsafeArchiveError, match="CVE-2025-64512"):
        check_pdfminer_version("20250506")
    with pytest.raises(UnsafeArchiveError):
        check_pdfminer_version("unknown")


def test_background_highlight_classification_red_and_orange():
    assert classify_highlight_rgb((1.0, 0.82, 0.82), is_background=True) == "red"
    assert classify_highlight_rgb((1.0, 0.90, 0.70), is_background=True) == "orange"
    assert classify_highlight_rgb((0.95, 0.95, 0.95), is_background=True) is None


def test_parse_pdf_report_foreground_and_background_highlights(tmp_path: Path):
    pdf_path = tmp_path / "cnki_report.pdf"
    _make_cnki_like_pdf(
        pdf_path,
        red_text="Heat duty is 1541.66 kW with 24 baffles and 392 tubes.",
        orange_text="Shell side pressure drop reaches 10.30 kPa under design load.",
        bg_pink_text="Overall heat transfer coefficient K equals 448.6 W/(m2*K).",
        bg_amber_text="Wall temperature difference is 43.21 C below 50 C limit.",
    )

    spans = parse_pdf_report(pdf_path)
    red_texts = [s.text for s in spans if s.level == "red"]
    orange_texts = [s.text for s in spans if s.level == "orange"]

    assert any("1541.66 kW" in t and "24 baffles" in t for t in red_texts)
    assert any("448.6" in t for t in red_texts)
    assert any("10.30 kPa" in t for t in orange_texts)
    assert any("43.21 C" in t for t in orange_texts)
    assert all("normal engineering baseline" not in s.text for s in spans)
    assert all(s.source_file == "cnki_report.pdf#p1" for s in spans)


def test_parse_report_path_standalone_pdf_and_pdf_only_zip(tmp_path: Path):
    pdf_path = tmp_path / "cqvip_only.pdf"
    _make_cnki_like_pdf(
        pdf_path,
        red_text="Red flagged engineering sentence with GB/T 151-2026 standard.",
        orange_text="Orange flagged sentence with 136.08 m2 area margin.",
        bg_pink_text="Pink highlight sentence with 33.46 kPa tube side drop.",
        bg_amber_text="Amber highlight sentence with 4 tube passes layout.",
    )

    res_pdf = parse_report_path(pdf_path)
    assert res_pdf["red_count"] == 2
    assert res_pdf["orange_count"] == 2

    # Wrap PDF inside a ZIP archive with no HTML files
    zip_path = tmp_path / "cqvip_bundle.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(pdf_path, "report/cqvip_only.pdf")

    res_zip = parse_report_path(zip_path)
    assert res_zip["red_count"] == 2
    assert res_zip["orange_count"] == 2
    assert res_zip["scanned_files"] == ["report/cqvip_only.pdf"]


def test_pdf_report_works_end_to_end_with_align_canary_and_cli(tmp_path: Path, capsys):
    docx_path = tmp_path / "thesis.docx"
    doc = Document()
    doc.add_paragraph("Heat duty is 1541.66 kW with 24 baffles and 392 tubes.")
    doc.add_paragraph("Shell side pressure drop reaches 10.30 kPa under design load.")
    doc.save(str(docx_path))

    before_pdf = tmp_path / "before.pdf"
    _make_cnki_like_pdf(
        before_pdf,
        red_text="Heat duty is 1541.66 kW with 24 baffles and 392 tubes.",
        orange_text="Shell side pressure drop reaches 10.30 kPa under design load.",
        bg_pink_text="Overall heat transfer coefficient K equals 448.6 W/(m2*K).",
        bg_amber_text="Wall temperature difference is 43.21 C below 50 C limit.",
    )

    after_pdf = tmp_path / "after.pdf"
    c = canvas.Canvas(str(after_pdf))
    c.setFillColorRGB(0.0, 0.0, 0.0)
    c.drawString(40, 760, "Rewritten clean engineering text about 1541.66 kW and 24 baffles.")
    c.setFillColorRGB(0.95, 0.50, 0.05)
    c.drawString(40, 725, "Shell side pressure drop reaches 10.30 kPa under design load.")
    c.save()

    aligned = align_report_to_docx(before_pdf, docx_path, min_score=0.30)
    assert aligned["matched_count"] >= 2

    cmp_res = compare_canary_reports(before_pdf, after_pdf)
    assert cmp_res["before"]["red_count"] == 2
    assert cmp_res["after"]["red_count"] == 0
    assert cmp_res["delta"]["red_span_delta"] == -2

    rc = cli_main(["parse-report", "--report", str(before_pdf)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["red_count"] == 2
    assert out["orange_count"] == 2
