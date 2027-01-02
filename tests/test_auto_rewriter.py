"""Adversarial pytest suite for R08 guarded auto-rewrite engine (auto_rewriter.py)."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from lxml import etree
import pytest

from eng_deai_guard.auto_rewriter import (
    OpenAICompatibleBackend,
    RuleBasedLocalBackend,
    auto_rewrite_docx,
    rewrite_paragraph_with_guard,
    sanitize_llm_output,
    select_rewrite_candidates,
)
from eng_deai_guard.cli import main as cli_main
from eng_deai_guard.ooxml_guard import verify_xml_invariance
from eng_deai_guard.provenance import verify_chain

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

BEM800_AI_PROSE = (
    "综上所述，针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I），"
    "值得一提的是，本设计依据 GB/T 151—2026 与 GB/T 150.1~150.4—2024 选用 392 根 "
    "φ25×2.5 mm 的 20# 换热管、4 管程及 24 块折流板，设计热负荷为 1,541.66 kW，"
    "总传热系数达 448.6 W/(m²·K)，壁温差小于 50 ℃ 且无需膨胀节[1-3][4,5]，具有重要意义。"
)

BEM800_CLEAN_REWRITE = (
    "针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I），"
    "按 GB/T 151—2026 和 GB/T 150.1~150.4—2024 布置 392 根 φ25×2.5 mm 的 20# 换热管，"
    "取 4 管程与 24 块折流板。核算设计热负荷 1,541.66 kW、总传热系数 448.6 W/(m²·K)，"
    "壳管壁温差小于 50 ℃，结构无需膨胀节[1-3][4,5]，满足工艺冷却要求。"
)


def _add_omml_paragraph(doc: Document, lead_text: str) -> None:
    p = doc.add_paragraph(lead_text)
    omath = etree.SubElement(p._p, f"{{{M_NS}}}oMath")
    mr = etree.SubElement(omath, f"{{{M_NS}}}r")
    mt = etree.SubElement(mr, f"{{{M_NS}}}t")
    mt.text = "Q=K*A*Δtm"


def _add_field_paragraph(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text)
    r = etree.SubElement(p._p, f"{{{W_NS}}}r")
    fc = etree.SubElement(r, f"{{{W_NS}}}fldChar")
    fc.set(f"{{{W_NS}}}fldCharType", "begin")


def _build_bem800_docx(path: Path) -> Path:
    doc = Document()
    doc.add_heading("第 2 章 煤油冷却器工艺计算", level=1)
    doc.add_paragraph(BEM800_AI_PROSE)
    _add_omml_paragraph(doc, "综上所述，传热基本方程如下（含 OMML 公式必须跳过）：")
    _add_field_paragraph(doc, "值得一提的是，设备装配结构见图 2-1（含 Word 域代码必须跳过）：")
    doc.add_paragraph("表 2-1 煤油冷却器主要设计参数汇总表")
    doc.add_paragraph("参考文献")
    doc.add_paragraph("[1] 国家市场监督管理总局. 热交换器: GB/T 151—2026[S]. 北京: 中国标准出版社, 2026.")
    doc.save(str(path))
    return path


def test_sanitize_llm_output_strips_think_fences_and_preamble() -> None:
    raw = (
        "<think>先检查数值 24 块和 1,541.66 kW</think>\n"
        "```text\n"
        "改写后的段落：\n"
        f"“{BEM800_CLEAN_REWRITE}”\n"
        "```"
    )
    cleaned = sanitize_llm_output(raw)
    assert cleaned == BEM800_CLEAN_REWRITE


def test_select_candidates_skips_omml_fields_headings_captions_and_refs(tmp_path: Path) -> None:
    src = _build_bem800_docx(tmp_path / "bem800.docx")
    sel = select_rewrite_candidates(src, platform="cnki")
    assert sel["mode"] == "standalone_scan"
    assert sel["protected_skipped_count"] == 2
    assert sel["candidate_count"] == 1
    assert sel["candidates"][0].paragraph_index == 1
    assert any("综上所述" in r for r in sel["candidates"][0].reasons)


def test_guarded_retry_self_heals_after_numeric_and_gb_drift() -> None:
    seen_messages = []

    def flaky_backend(messages):
        seen_messages.append(messages)
        if len(seen_messages) == 1:
            # Attempt 1: corrupts 24 -> 20 and drops GB/T 151—2026
            return (
                "针对年产198000吨煤油冷却器（型号 BEM800-0.4/0.3-136-4.5/25-4I），"
                "按 GB/T 150.1~150.4—2024 布置 392 根 φ25×2.5 mm 的 20# 换热管，"
                "取 4 管程与 20 块折流板，热负荷 1,541.66 kW，K=448.6 W/(m²·K)，"
                "壁温差小于 50 ℃，无需膨胀节[1-3][4,5]。"
            )
        # Verify retry prompt actually feeds back the validator errors.
        last_user = messages[-1]["content"]
        assert "硬错误" in last_user
        assert "24" in last_user or "GB/T151" in last_user
        return f"改写如下：\n{BEM800_CLEAN_REWRITE}"

    outcome = rewrite_paragraph_with_guard(
        1, BEM800_AI_PROSE, flaky_backend, platform="cnki", max_retries=3
    )
    assert outcome.status == "ACCEPTED"
    assert outcome.attempts == 2
    assert outcome.final_text == BEM800_CLEAN_REWRITE


def test_guarded_retry_fails_closed_when_llm_keeps_corrupting() -> None:
    def always_corrupt(_messages):
        # Permanently drops 1,541.66 kW and 24 块
        return "煤油冷却器换热性能良好，满足工艺要求，无需膨胀节。"

    outcome = rewrite_paragraph_with_guard(
        1, BEM800_AI_PROSE, always_corrupt, platform="cnki", max_retries=3
    )
    assert outcome.status == "FAILED_KEPT_ORIGINAL"
    assert outcome.attempts == 3
    assert outcome.final_text == BEM800_AI_PROSE
    assert len(outcome.last_hard_errors) > 0


def test_auto_rewrite_docx_end_to_end_local_rules_cache_audit_and_html(tmp_path: Path) -> None:
    src = _build_bem800_docx(tmp_path / "src.docx")
    out = tmp_path / "out.docx"
    cache_file = tmp_path / "cache.json"
    audit_log = tmp_path / "audit.jsonl"
    html_out = tmp_path / "diff_report.html"

    res1 = auto_rewrite_docx(
        src,
        out,
        backend=RuleBasedLocalBackend(),
        platform="cnki",
        cache_path=cache_file,
        audit_log=audit_log,
        report_html=html_out,
        model_tag="local-rules",
    )
    assert res1["accepted_count"] == 1
    assert res1["failed_kept_original_count"] == 0
    assert res1["protected_skipped_count"] == 2
    assert res1["xml_invariance_verified"] is True

    inv_ok, diffs = verify_xml_invariance(src, out)
    assert inv_ok, f"XML invariance broken: {diffs}"

    rewritten_doc = Document(str(out))
    p1 = rewritten_doc.paragraphs[1].text
    assert "综上所述" not in p1
    assert "值得一提的是" not in p1
    assert "BEM800-0.4/0.3-136-4.5/25-4I" in p1
    assert "24 块" in p1
    assert "1,541.66 kW" in p1
    assert "GB/T 151—2026" in p1

    # Verify SHA-256 provenance ledger & HTML report
    chain = verify_chain(audit_log)
    assert chain["intact"] is True
    assert html_out.exists()
    html_text = html_out.read_text(encoding="utf-8")
    assert "<script" not in html_text.lower()

    # Second run with same cache must hit CACHED without calling backend!
    calls = {"n": 0}

    def counting_backend(_msgs):
        calls["n"] += 1
        return BEM800_CLEAN_REWRITE

    out2 = tmp_path / "out2.docx"
    res2 = auto_rewrite_docx(
        src,
        out2,
        backend=counting_backend,
        platform="cnki",
        cache_path=cache_file,
        model_tag="local-rules",
    )
    assert calls["n"] == 0
    assert res2["outcomes"][0]["status"] == "CACHED"


def test_openai_compatible_backend_presets_and_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEAI_API_BASE", raising=False)
    monkeypatch.delenv("DEAI_API_KEY", raising=False)
    monkeypatch.delenv("DEAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-deepseek")

    ds = OpenAICompatibleBackend.from_env(preset="deepseek")
    assert ds.api_base == "https://api.deepseek.com/v1"
    assert ds.model == "deepseek-chat"
    assert ds.api_key == "sk-test-deepseek"

    ol = OpenAICompatibleBackend.from_env(preset="ollama")
    assert ol.api_base == "http://127.0.0.1:11434/v1"
    assert ol.model == "qwen2.5:14b"


def test_cli_auto_rewrite_dry_run_and_local_rules_and_crossrefs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _build_bem800_docx(tmp_path / "cli_src.docx")
    out = tmp_path / "cli_out.docx"

    rc_dry = cli_main(["auto-rewrite", "--src", str(src), "--dry-run"])
    assert rc_dry == 0
    dry_data = json.loads(capsys.readouterr().out)
    assert dry_data["dry_run"] is True
    assert dry_data["candidate_count"] == 1

    rc_run = cli_main(
        [
            "auto-rewrite",
            "--src",
            str(src),
            "--out",
            str(out),
            "--backend",
            "local-rules",
        ]
    )
    assert rc_run == 0
    run_data = json.loads(capsys.readouterr().out)
    assert run_data["accepted_count"] == 1
    assert out.exists()

    rc_xref = cli_main(["audit-crossrefs", "--docx", str(out)])
    assert rc_xref in (0, 1)
    xref_data = json.loads(capsys.readouterr().out)
    assert "passed" in xref_data
