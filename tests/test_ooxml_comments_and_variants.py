"""Adversarial pytest suite for R09 OOXML <w:comment> injector, ~$ lock guard & multi-variant reranking."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from lxml import etree
import pytest

from eng_deai_guard.auto_rewriter import (
    RuleBasedLocalBackend,
    auto_rewrite_docx,
    rewrite_paragraph_multi_variant,
)
from eng_deai_guard.cli import main as cli_main
from eng_deai_guard.ooxml_comments import (
    DocumentOpenError,
    attach_docx_comments,
    read_docx_comments,
)
from eng_deai_guard.ooxml_guard import verify_xml_invariance

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

BEM800_ORIGINAL = (
    "综上所述，针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I），"
    "本设计依据 GB/T 151—2026 与 GB/T 150.1~150.4—2024 选用 392 根 "
    "φ25×2.5 mm 的 20# 换热管、4 管程及 24 块折流板，设计热负荷为 1,541.66 kW，"
    "总传热系数达 448.6 W/(m²·K)，壁温差小于 50 ℃ 且无需膨胀节[1-3][4,5]。"
)


def _build_bem800_protected_docx(path: Path) -> Path:
    doc = Document()
    doc.add_heading("第 3 章 传热与结构校核", level=1)
    doc.add_paragraph(BEM800_ORIGINAL)

    # Protected OMML equation paragraph that ALSO contains AI cliché '综上所述，'
    p_eq = doc.add_paragraph(
        "综上所述，依据 GB/T 151—2026 核算总传热系数 448.6 W/(m²·K) 时，采用传热基本方程："
    )
    omath = etree.SubElement(p_eq._p, f"{{{M_NS}}}oMath")
    mr = etree.SubElement(omath, f"{{{M_NS}}}r")
    mt = etree.SubElement(mr, f"{{{M_NS}}}t")
    mt.text = "Q=K*A*Δtm"

    # Protected Word field paragraph with AI cliché '值得一提的是，'
    p_fld = doc.add_paragraph("值得一提的是，BEM800-0.4/0.3-136-4.5/25-4I 结构装配见图 3-1。")
    r = etree.SubElement(p_fld._p, f"{{{W_NS}}}r")
    fc = etree.SubElement(r, f"{{{W_NS}}}fldChar")
    fc.set(f"{{{W_NS}}}fldCharType", "begin")

    doc.save(str(path))
    return path


def test_attach_comments_preserves_omml_fields_and_existing_advisor_comments(
    tmp_path: Path,
) -> None:
    src = _build_bem800_protected_docx(tmp_path / "thesis.docx")
    step1 = tmp_path / "step1_advisor.docx"
    step2 = tmp_path / "step2_guarded.docx"

    # First pass: advisor comment on paragraph 1
    res1 = attach_docx_comments(
        src, step1, {1: "导师批注：请核对 24 块折流板间距。"}, author="指导教师", initials="DS"
    )
    assert res1["attached_count"] == 1
    assert res1["xml_invariance_verified"] is True

    # Second pass: tool comments on protected OMML & field paragraphs (indices 2 and 3)
    res2 = attach_docx_comments(
        step1,
        step2,
        {
            2: "公式段保护建议：删去段首“综上所述，”。",
            3: "域代码段保护建议：删去段首“值得一提的是，”。",
        },
        author="eng_deai_guard",
        initials="EDG",
    )
    assert res2["preserved_existing_comments"] == 1
    assert res2["attached_count"] == 2
    assert res2["xml_invariance_verified"] is True

    ok, diffs = verify_xml_invariance(src, step2)
    assert ok, f"XML invariance broken after commenting: {diffs}"

    comments = read_docx_comments(step2)
    assert len(comments) == 3
    assert [c["id"] for c in comments] == [1, 2, 3]
    assert comments[0]["author"] == "指导教师"
    assert "24 块折流板" in comments[0]["text"]
    assert "公式段保护建议" in comments[1]["text"]
    assert "域代码段保护建议" in comments[2]["text"]


def test_word_lock_file_guard_blocks_unless_forced(tmp_path: Path) -> None:
    src = _build_bem800_protected_docx(tmp_path / "open_thesis.docx")
    lock_file = tmp_path / "~$open_thesis.docx"
    lock_file.write_text("lock", encoding="utf-8")
    out = tmp_path / "out.docx"

    with pytest.raises(DocumentOpenError):
        attach_docx_comments(src, out, {2: "test"})

    res = attach_docx_comments(src, out, {2: "forced comment"}, force=True)
    assert res["attached_count"] == 1
    assert out.exists()


def test_multi_variant_best_of_n_picks_cleanest_high_cv_variant() -> None:
    call_idx = {"n": 0}

    def multi_backend(_messages):
        call_idx["n"] += 1
        # Variant 1: valid zero-loss, but still contains a suspense em-dash warning '——'
        if call_idx["n"] == 1:
            return (
                "针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I）——"
                "依据 GB/T 151—2026 与 GB/T 150.1~150.4—2024 选用 392 根 φ25×2.5 mm 的 20# 换热管，"
                "采用 4 管程和 24 块折流板，设计热负荷为 1,541.66 kW，总传热系数 448.6 W/(m²·K)，"
                "壁温差小于 50 ℃ 且无需膨胀节[1-3][4,5]。"
            )
        # Variant 2 (attempt 1 & retry): corrupts 24 -> 20 so it fails
        if call_idx["n"] in (2, 3):
            return (
                "针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I），"
                "选用 392 根 φ25×2.5 mm 的 20# 换热管与 20 块折流板。"
            )
        # Variant 3: clean zero-loss, zero style warnings, varied short+long sentence cadence
        return (
            "本课题针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I）开展设计。"
            "按 GB/T 151—2026 和 GB/T 150.1~150.4—2024 规范，布置 392 根 φ25×2.5 mm 的 20# 换热管，取 4 管程与 24 块折流板。"
            "核算热负荷 1,541.66 kW，总传热系数 448.6 W/(m²·K)。"
            "因壁温差小于 50 ℃，结构无需膨胀节[1-3][4,5]。"
        )

    outcome = rewrite_paragraph_multi_variant(
        1,
        BEM800_ORIGINAL,
        multi_backend,
        variants=3,
        platform="cnki",
        max_retries=2,
    )
    assert outcome.status == "ACCEPTED"
    assert outcome.variants_generated == 3
    assert outcome.variants_accepted == 2
    assert "——" not in outcome.final_text
    assert "24 块" in outcome.final_text
    assert "1,541.66 kW" in outcome.final_text


def test_auto_rewrite_with_comment_protected_and_cli_annotate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _build_bem800_protected_docx(tmp_path / "src.docx")
    out = tmp_path / "rewritten_with_comments.docx"

    res = auto_rewrite_docx(
        src,
        out,
        backend=RuleBasedLocalBackend(),
        platform="cnki",
        variants=2,
        comment_protected=True,
        model_tag="local-rules",
    )
    assert res["accepted_count"] == 1
    assert res["xml_invariance_verified"] is True
    assert res["comment_protected_summary"] is not None
    assert res["comment_protected_summary"]["attached_count"] == 2

    comments = read_docx_comments(out)
    assert len(comments) == 2
    assert any("工科降AI人工核对" in c["text"] for c in comments)

    ok, diffs = verify_xml_invariance(src, out)
    assert ok, f"OMML invariance failed: {diffs}"

    # Verify CLI annotate-docx works end-to-end
    comments_json = tmp_path / "comments.json"
    comments_json.write_text(json.dumps({"2": "CLI 批注验证"}, ensure_ascii=False), encoding="utf-8")
    cli_out = tmp_path / "cli_annotated.docx"
    rc = cli_main(
        [
            "annotate-docx",
            "--src",
            str(src),
            "--out",
            str(cli_out),
            "--comments",
            str(comments_json),
        ]
    )
    assert rc == 0
    cli_data = json.loads(capsys.readouterr().out)
    assert cli_data["attached_count"] == 1
    assert read_docx_comments(cli_out)[0]["text"] == "CLI 批注验证"
