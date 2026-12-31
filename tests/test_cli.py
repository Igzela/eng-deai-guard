"""End-to-end CLI tests for eng_deai_guard.cli (R05)."""

import json
from pathlib import Path

from eng_deai_guard.cli import main
from tests.test_canary_and_align import _build_multi_chapter_thesis
from tests.test_citation_audit import _build_citation_docx
from tests.test_ooxml_guard import _build_engineering_docx
from tests.test_table_prose_audit import _build_kerosene_cooler_table_docx


def test_cli_validate_pass_and_fail_exit_codes(tmp_path: Path):
    ok_file = tmp_path / "ok.json"
    ok_file.write_text(
        json.dumps(
            {
                "original": "本设计依据 GB/T 151—2026 采用 4 管程与 24 块折流板，热负荷 1,541.66 kW [1-3]。",
                "rewritten": "按 GB/T 151—2026 要求，该换热器取 4 管程和 24 块折流板，设计热负荷为 1541.66 kW [1-3]。",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    assert main(["validate", "--input", str(ok_file), "--platform", "cnki", "--strict-style"]) == 0

    bad_file = tmp_path / "bad.json"
    bad_file.write_text(
        json.dumps(
            {
                "original": "本设计依据 GB/T 151—2026 采用 4 管程与 24 块折流板，热负荷 1,541.66 kW [1-3]。",
                "rewritten": "按 GB/T 151—2026 要求，该换热器取 2 管程和 24 块折流板，设计热负荷为 1541.66 kW [1-3]。",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    assert main(["validate", "--input", str(bad_file), "--platform", "cnki"]) == 1


def test_cli_inspect_safe_apply_and_verify_audit(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "sample.docx")
    out = tmp_path / "out.docx"
    audit_log = tmp_path / "audit.jsonl"
    rew_file = tmp_path / "rewrites.json"
    rew_file.write_text(
        json.dumps(
            {
                "0": "依据 GB/T 151—2026，该煤油冷却器壳体取 Q345R，设 24 块折流板[1-3]，满足 4 管程传热要求[4,5]。",
                "1": "尝试覆盖公式段（会被跳过并记入哈希链）",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    assert main(["inspect-docx", "--docx", str(src)]) == 0
    assert (
        main(
            [
                "safe-apply",
                "--src",
                str(src),
                "--out",
                str(out),
                "--rewrites",
                str(rew_file),
                "--platform",
                "cnki",
                "--audit-log",
                str(audit_log),
            ]
        )
        == 0
    )
    assert out.exists()
    assert main(["verify-audit", "--audit-log", str(audit_log)]) == 0


def test_cli_parse_report_align_rhythm_and_canary_pipeline(tmp_path: Path, capsys):
    src = _build_multi_chapter_thesis(tmp_path / "full.docx")
    html_before = tmp_path / "before.html"
    html_after = tmp_path / "after.html"
    html_before.write_text(
        '<html><body><span class="span-ai">年产198000吨煤油冷却器是炼化装置常减压工序的关键换热设备，优选型号 BEM800-0.4/0.3-136-4.5/25-4I。</span></body></html>',
        encoding="utf-8",
    )
    html_after.write_text("<html><body><p>已全部转黑。</p></body></html>", encoding="utf-8")

    assert main(["parse-report", "--report", str(html_before)]) == 0
    assert json.loads(capsys.readouterr().out)["red_count"] == 1

    assert main(["align-report", "--report", str(html_before), "--docx", str(src)]) == 0
    aligned = json.loads(capsys.readouterr().out)
    assert aligned["matched_count"] == 1
    assert len(aligned["safe_target_paragraphs"]) == 1

    assert main(["rhythm-check", "--docx", str(src)]) == 0
    assert "window_count" in json.loads(capsys.readouterr().out)

    canary_a = tmp_path / "canary_A.docx"
    canary_b = tmp_path / "canary_B.docx"
    manifest = tmp_path / "manifest.json"
    assert (
        main(
            [
                "canary-sample",
                "--docx",
                str(src),
                "--out",
                str(canary_a),
                "--manifest",
                str(manifest),
                "--target-chars",
                "2400",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["in_target_range"] is True

    assert (
        main(
            [
                "canary-sample",
                "--docx",
                str(src),
                "--out",
                str(canary_b),
                "--manifest",
                str(manifest),
                "--pair-from-manifest",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["missing_indices"] == []

    assert main(["compare-canary", "--before", str(html_before), "--after", str(html_after)]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "EFFECTIVE_DROP"


def test_cli_audit_tables_and_audit_citations_exit_codes(tmp_path: Path):
    ok_tbl = _build_kerosene_cooler_table_docx(tmp_path / "ok_tbl.docx")
    bad_tbl = _build_kerosene_cooler_table_docx(tmp_path / "bad_tbl.docx", prose_area="136.8 m²")
    assert main(["audit-tables", "--docx", str(ok_tbl)]) == 0
    assert main(["audit-tables", "--docx", str(bad_tbl)]) == 1

    ok_cit = _build_citation_docx(tmp_path / "ok_cit.docx")
    bad_cit = _build_citation_docx(tmp_path / "bad_cit.docx", include_textbook=True)
    assert main(["audit-citations", "--docx", str(ok_cit), "--expected-count", "5"]) == 0
    assert main(["audit-citations", "--docx", str(bad_cit), "--expected-count", "5"]) == 1
