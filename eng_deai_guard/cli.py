"""Unified CLI entrypoint for eng_deai_guard (R05)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Dict

from docx import Document

from .canary_and_align import (
    align_report_to_docx,
    build_canary_sample,
    compare_canary_reports,
    extract_paired_canary,
)
from .citation_audit import audit_citations_docx
from .ooxml_guard import inspect_docx, safe_apply_rewrites
from .provenance import verify_chain
from .rhythm_profiler import profile_cross_paragraph_windows
from .safe_report_parser import parse_report_path
from .table_prose_audit import audit_table_prose_consistency
from .validator import validate_clones, validate_pair


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="eng-deai-guard",
        description="Engineering thesis zero-loss validator, OMML guard, report aligner, A/B canary, table/citation auditor & audit ledger.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate original vs rewritten JSON file.")
    p_val.add_argument("--input", required=True, help="JSON file with {original, rewritten} or {original, variants}.")
    p_val.add_argument("--platform", choices=["cnki", "cqvip", "en_abstract"], default="cnki")
    p_val.add_argument("--strict-style", action="store_true")
    p_val.add_argument("--max-pair-sim", type=float, default=0.78)

    p_insp = sub.add_parser("inspect-docx", help="Classify every paragraph in a .docx as SAFE_PROSE or PROTECTED.")
    p_insp.add_argument("--docx", required=True, help="Path to target .docx file.")

    p_apply = sub.add_parser("safe-apply", help="Safely apply validated rewrites ONLY to SAFE_PROSE paragraphs.")
    p_apply.add_argument("--src", required=True, help="Source .docx path.")
    p_apply.add_argument("--out", required=True, help="Output .docx path.")
    p_apply.add_argument("--rewrites", required=True, help="JSON mapping paragraph index -> rewritten text.")
    p_apply.add_argument("--platform", choices=["cnki", "cqvip", "en_abstract"], default="cnki")
    p_apply.add_argument("--strict-style", action="store_true")
    p_apply.add_argument("--audit-log", default=None, help="Optional JSONL SHA-256 provenance ledger path.")

    p_rep = sub.add_parser("parse-report", help="Safely parse CNKI/CQVIP .zip or .html report (anti-Zip-Slip).")
    p_rep.add_argument("--report", required=True, help="Path to official .zip or .html report.")

    p_rhy = sub.add_parser("rhythm-check", help="Run zero-GPU 300-550 char cross-paragraph rhythm profiler on .docx.")
    p_rhy.add_argument("--docx", required=True, help="Path to target .docx file.")

    p_align = sub.add_parser("align-report", help="Fuzzy-align CNKI/CQVIP red spans back to .docx paragraph indices.")
    p_align.add_argument("--report", required=True, help="Path to official .zip or .html report.")
    p_align.add_argument("--docx", required=True, help="Path to target .docx thesis.")
    p_align.add_argument("--min-score", type=float, default=0.30)

    p_can = sub.add_parser("canary-sample", help="Build deterministic chapter-stratified 2000-3000 char A/B Canary .docx.")
    p_can.add_argument("--docx", required=True, help="Source .docx path.")
    p_can.add_argument("--out", required=True, help="Output Canary .docx path.")
    p_can.add_argument("--manifest", required=True, help="Output or input JSON manifest path.")
    p_can.add_argument("--pair-from-manifest", action="store_true", help="Extract paired B sample from rewritten .docx using existing manifest.")
    p_can.add_argument("--target-chars", type=int, default=2500)
    p_can.add_argument("--seed", type=int, default=42)

    p_cmp = sub.add_parser("compare-canary", help="Compare Before vs After official CNKI/CQVIP Canary reports.")
    p_cmp.add_argument("--before", required=True, help="Baseline A official .zip or .html report.")
    p_cmp.add_argument("--after", required=True, help="Rewritten B official .zip or .html report.")

    p_ver = sub.add_parser("verify-audit", help="Verify SHA-256 hash-chain integrity of a JSONL provenance ledger.")
    p_ver.add_argument("--audit-log", required=True, help="Path to JSONL provenance ledger.")

    p_tbl = sub.add_parser("audit-tables", help="Cross-check <w:tbl> engineering parameter tables against narrative prose.")
    p_tbl.add_argument("--docx", required=True, help="Path to target .docx thesis.")

    p_cit = sub.add_parser("audit-citations", help="Audit GB/T 7714-2015/2025 citations, bibliography 1-to-1 integrity & textbook ban.")
    p_cit.add_argument("--docx", required=True, help="Path to target .docx thesis.")
    p_cit.add_argument("--std", choices=["2015", "2025"], default="2025")
    p_cit.add_argument("--expected-count", type=int, default=None, help="Optional expected bibliography count (e.g. 34).")
    p_cit.add_argument("--allow-textbooks", action="store_true", help="Disable [M]/textbook ban check.")

    args = parser.parse_args(argv)

    if args.command == "validate":
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        if "variants" in data:
            res = validate_clones(
                data["original"],
                data["variants"],
                platform=args.platform,
                max_pair_sim=args.max_pair_sim,
                strict_style=args.strict_style,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res["passed"] else 1
        res = validate_pair(
            data["original"],
            data["rewritten"],
            platform=args.platform,
            strict_style=args.strict_style,
        )
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        return 0 if res.passed else 1

    if args.command == "inspect-docx":
        report = inspect_docx(args.docx)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if args.command == "safe-apply":
        raw_map = json.loads(Path(args.rewrites).read_text(encoding="utf-8"))
        rewrites: Dict[int, str] = {int(k): str(v) for k, v in raw_map.items()}
        summary = safe_apply_rewrites(
            args.src,
            args.out,
            rewrites,
            platform=args.platform,
            strict_style=args.strict_style,
            audit_log=args.audit_log,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if not summary["failed_validation"] else 1

    if args.command == "parse-report":
        res = parse_report_path(args.report)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "rhythm-check":
        doc = Document(args.docx)
        paras = [p.text for p in doc.paragraphs]
        res = profile_cross_paragraph_windows(paras)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "align-report":
        res = align_report_to_docx(args.report, args.docx, min_score=args.min_score)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "canary-sample":
        if args.pair_from_manifest:
            res = extract_paired_canary(args.docx, args.manifest, args.out)
        else:
            res = build_canary_sample(
                args.docx,
                args.out,
                manifest_out=args.manifest,
                target_chars=args.target_chars,
                seed=args.seed,
            )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "compare-canary":
        res = compare_canary_reports(args.before, args.after)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "verify-audit":
        res = verify_chain(args.audit_log)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["intact"] else 1

    if args.command == "audit-tables":
        res = audit_table_prose_consistency(args.docx)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    if args.command == "audit-citations":
        res = audit_citations_docx(
            args.docx,
            std=args.std,
            ban_textbooks=not args.allow_textbooks,
            expected_count=args.expected_count,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
