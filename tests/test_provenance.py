"""Adversarial pytest suite for eng_deai_guard.provenance (SHA-256 hash-chained ledger)."""

import json
from pathlib import Path

from eng_deai_guard.ooxml_guard import safe_apply_rewrites
from eng_deai_guard.provenance import append_event, verify_chain
from tests.test_ooxml_guard import _build_engineering_docx


def test_provenance_chain_verifies_and_detects_tampering(tmp_path: Path):
    ledger = tmp_path / "audit.jsonl"
    append_event(ledger, stage="inspect", status="PASS", payload={"safe": 10})
    append_event(ledger, stage="canary", status="PASS", payload={"chars": 2480})
    append_event(ledger, stage="safe_apply", status="COMMITTED", payload={"applied": [0]})

    ok = verify_chain(ledger)
    assert ok["intact"] is True
    assert ok["total_records"] == 3
    assert ok["broken_links"] == []

    # Tamper with record #1 payload without recomputing chain
    lines = ledger.read_text(encoding="utf-8").splitlines()
    rec1 = json.loads(lines[1])
    rec1["payload"]["chars"] = 9999
    lines[1] = json.dumps(rec1, ensure_ascii=False, sort_keys=True)
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")

    bad = verify_chain(ledger)
    assert bad["intact"] is False
    assert any(b["reason"] == "entry_hash_tampered" and b["seq"] == 1 for b in bad["broken_links"])


def test_safe_apply_records_blocked_guards_before_commit_on_hash_chain(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "thesis.docx")
    out = tmp_path / "thesis_out.docx"
    ledger = tmp_path / "provenance.jsonl"

    # Mix: para 0 tampers 24 -> 20 (BLOCKED_VALIDATION), para 1 targets OMML (BLOCKED_PROTECTED)
    rewrites = {
        0: "按 GB/T 151—2026 规定，该煤油冷却器壳体取 Q345R 并配置 20 块折流板[1-3]，可满足 4 管程换热需求[4,5]。",
        1: "试图覆盖公式段",
    }
    summary = safe_apply_rewrites(src, out, rewrites, platform="cnki", audit_log=ledger)
    assert summary["applied_indices"] == []
    assert len(summary["failed_validation"]) == 1
    assert len(summary["skipped_protected"]) == 1

    # All 3 events (BLOCKED_VALIDATION, BLOCKED_PROTECTED, COMMITTED) must be chained cleanly
    chain = verify_chain(ledger)
    assert chain["intact"] is True
    assert chain["total_records"] == 3

    statuses = [
        json.loads(ln)["status"]
        for ln in ledger.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert statuses == ["BLOCKED_VALIDATION", "BLOCKED_PROTECTED", "COMMITTED"]
