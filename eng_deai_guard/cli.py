"""Unified CLI entrypoint for eng_deai_guard (R13)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Dict

from docx import Document

from .auto_rewriter import (
    OpenAICompatibleBackend,
    RuleBasedLocalBackend,
    auto_rewrite_docx,
)
from .bilingual_audit import (
    audit_bilingual_pair,
    extract_abstracts_from_docx,
    lint_en_abstract,
    load_glossary,
)
from .canary_and_align import (
    align_report_to_docx,
    build_canary_sample,
    compare_canary_reports,
    extract_paired_canary,
)
from .citation_audit import audit_citations_docx
from .crossref_audit import audit_crossrefs_docx
from .html_evidence_report import export_html_evidence_report
from .ooxml_comments import attach_docx_comments
from .ooxml_guard import inspect_docx, safe_apply_rewrites
from .provenance import verify_chain
from .rhythm_profiler import profile_cross_paragraph_windows
from .safe_report_parser import parse_report_path
from .table_prose_audit import audit_table_prose_consistency
from .translation_audit import audit_translation_docx
from .validator import validate_clones, validate_pair


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="eng-deai-guard",
        description="Engineering thesis zero-loss validator, guarded auto-rewriter, OMML guard, report aligner, A/B canary, table/citation/crossref/bilingual auditor, HTML evidence exporter & audit ledger.",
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

    p_auto = sub.add_parser(
        "auto-rewrite",
        help="One-command detect -> guarded LLM/local de-AI rewrite -> zero-loss retry -> safe .docx writeback + HTML diff.",
    )
    p_auto.add_argument("--src", required=True, help="Source .docx thesis path.")
    p_auto.add_argument("--out", default=None, help="Output rewritten .docx path (required unless --dry-run).")
    p_auto.add_argument("--platform", choices=["cnki", "cqvip", "en_abstract"], default="cnki")
    p_auto.add_argument("--report", default=None, help="Optional official CNKI/CQVIP .zip/.html/.pdf report to target red spans.")
    p_auto.add_argument(
        "--backend",
        choices=["openai-compat", "local-rules"],
        default="openai-compat",
        help="Rewrite backend: OpenAI-compatible HTTP API (DeepSeek/Gemini/Ollama/OpenAI) or zero-API local cliché rules.",
    )
    p_auto.add_argument(
        "--preset",
        choices=["deepseek", "gemini", "openai", "ollama"],
        default=None,
        help="Provider preset for openai-compat backend.",
    )
    p_auto.add_argument("--api-base", default=None, help="Override OpenAI-compatible API base URL (or env DEAI_API_BASE).")
    p_auto.add_argument("--api-key", default=None, help="Override API key (prefer env DEAI_API_KEY / DEEPSEEK_API_KEY / GEMINI_API_KEY).")
    p_auto.add_argument("--model", default=None, help="Override model name (or env DEAI_MODEL).")
    p_auto.add_argument("--max-retries", type=int, default=3, help="Max guarded retry attempts per paragraph (default 3).")
    p_auto.add_argument("--variants", type=int, default=1, help="Shadow-clone multi-variant count (e.g., 3) for best-of-N selection.")
    p_auto.add_argument("--max-pair-sim", type=float, default=0.78, help="Max pairwise similarity for shadow-clone diversity filter.")
    p_auto.add_argument("--comment-protected", action="store_true", help="Attach non-destructive Word <w:comment> suggestions to flagged PROTECTED formula/field paragraphs.")
    p_auto.add_argument("--min-chars", type=int, default=35, help="Minimum paragraph length for standalone scan.")
    p_auto.add_argument("--strict-style", action="store_true", help="Escalate platform style warnings into retry triggers.")
    p_auto.add_argument("--rewrite-all-safe", action="store_true", help="Rewrite all eligible SAFE_PROSE paragraphs, not just flagged ones.")
    p_auto.add_argument("--dry-run", action="store_true", help="Only scan and list candidate SAFE_PROSE & PROTECTED paragraphs (no API calls).")
    p_auto.add_argument("--cache", default=None, help="Optional JSON checkpoint cache path for resumable runs.")
    p_auto.add_argument("--audit-log", default=None, help="Optional JSONL SHA-256 provenance ledger path.")
    p_auto.add_argument("--report-html", default=None, help="Optional path to auto-export before/after HTML diff & evidence report.")

    p_ann = sub.add_parser("annotate-docx", help="Attach non-destructive Word <w:comment> annotations from a JSON map without editing body text or OMML.")
    p_ann.add_argument("--src", required=True, help="Source .docx path.")
    p_ann.add_argument("--out", required=True, help="Output annotated review .docx path.")
    p_ann.add_argument("--comments", required=True, help="JSON mapping paragraph index -> comment string or list of strings.")
    p_ann.add_argument("--author", default="eng_deai_guard", help="Word comment author name.")
    p_ann.add_argument("--force", action="store_true", help="Ignore Microsoft Word ~$ lock file check.")

    p_rep = sub.add_parser("parse-report", help="Safely parse CNKI/CQVIP .zip, .html, or .pdf report (anti-Zip-Slip + CVE-gated pdfminer).")
    p_rep.add_argument("--report", required=True, help="Path to official .zip, .html, or .pdf report.")

    p_rhy = sub.add_parser("rhythm-check", help="Run zero-GPU 300-550 char cross-paragraph rhythm profiler on .docx.")
    p_rhy.add_argument("--docx", required=True, help="Path to target .docx file.")

    p_align = sub.add_parser("align-report", help="Fuzzy-align CNKI/CQVIP red spans back to .docx paragraph indices.")
    p_align.add_argument("--report", required=True, help="Path to official .zip, .html, or .pdf report.")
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

    p_xref = sub.add_parser("audit-crossrefs", help="Audit Figure/Table/Equation numbering, SEQ/REF broken fields & internal near-duplicate sentences.")
    p_xref.add_argument("--docx", required=True, help="Path to target .docx thesis.")
    p_xref.add_argument("--dup-threshold", type=float, default=0.80, help="Near-duplicate Jaccard threshold (default 0.80).")

    p_bi = sub.add_parser("audit-bilingual", help="Audit ZH<->EN numerical/standard parity & one-way engineering glossary lock.")
    p_bi.add_argument("--docx", default=None, help="Optional .docx thesis to auto-extract '摘要' and 'Abstract'.")
    p_bi.add_argument("--zh", default=None, help="Path to Chinese text file (alternative to --docx).")
    p_bi.add_argument("--en", default=None, help="Path to English text file (alternative to --docx).")
    p_bi.add_argument("--glossary", default=None, help="Optional custom JSON glossary override.")
    p_bi.add_argument("--strict-glossary", action="store_true", help="Escalate missing glossary terms from WARNING to ERROR.")

    p_en = sub.add_parser("lint-en-abstract", help="Lint an academic English abstract for structural LLM tells & excess style words.")
    p_en.add_argument("--en", default=None, help="Path to English abstract text file.")
    p_en.add_argument("--docx", default=None, help="Optional .docx thesis to auto-extract 'Abstract'.")
    p_en.add_argument("--min-words", type=int, default=100)
    p_en.add_argument("--gate-score", type=float, default=25.0)

    p_exp = sub.add_parser("export-report", help="Export single-file offline A4-printable static HTML Defense Evidence & Audit Report.")
    p_exp.add_argument("--docx", required=True, help="Path to target .docx thesis.")
    p_exp.add_argument("--out", required=True, help="Output .html report path.")
    p_exp.add_argument("--before-docx", default=None, help="Optional baseline .docx for side-by-side prose diff.")
    p_exp.add_argument("--audit-log", default=None, help="Optional JSONL SHA-256 provenance ledger.")
    p_exp.add_argument("--canary-json", default=None, help="Optional Layer-2 official Canary comparison JSON.")
    p_exp.add_argument("--glossary", default=None, help="Optional custom JSON glossary override.")
    p_exp.add_argument("--expected-count", type=int, default=None, help="Optional expected bibliography count (e.g. 34).")
    p_exp.add_argument("--std", choices=["2015", "2025"], default="2025")
    p_exp.add_argument("--allow-textbooks", action="store_true")
    p_exp.add_argument("--strict-glossary", action="store_true")
    p_exp.add_argument("--annotate-out", default=None, help="Optional path to export a non-destructive Word review .docx with all Layer-1 findings attached as <w:comment> annotations.")


    p_tr = sub.add_parser(
        "audit-translation",
        help="Audit paragraph-aligned EN->ZH foreign translation for numerical/unit/citation/fig parity, heat-exchanger terminology lock, cross-paragraph consistency & Chinese translationese.",
    )
    p_tr.add_argument("--en", required=True, help="Path to English source paper (.docx or .txt).")
    p_tr.add_argument("--zh", required=True, help="Path to Chinese translation (.docx or .txt).")
    p_tr.add_argument("--glossary", default=None, help="Optional custom EN->ZH JSON glossary override.")
    p_tr.add_argument("--strict-glossary", action="store_true", help="Escalate missing ZH terms from WARNING to ERROR.")
    p_tr.add_argument("--annotate-out", default=None, help="Optional path to export a non-destructive Word review .docx with translation findings as <w:comment> annotations.")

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

    if args.command == "auto-rewrite":
        if not args.dry_run and not args.out:
            parser.error("auto-rewrite requires --out unless --dry-run is set.")
            return 2
        backend = None
        model_tag = "dry-run"
        if not args.dry_run:
            if args.backend == "local-rules":
                backend = RuleBasedLocalBackend()
                model_tag = "local-rules"
            else:
                backend = OpenAICompatibleBackend.from_env(
                    preset=args.preset,
                    api_base=args.api_base,
                    api_key=args.api_key,
                    model=args.model,
                )
                model_tag = backend.model
        res = auto_rewrite_docx(
            args.src,
            args.out or args.src,
            backend=backend,
            platform=args.platform,
            report_path=args.report,
            strict_style=args.strict_style,
            max_retries=args.max_retries,
            variants=args.variants,
            max_pair_sim=args.max_pair_sim,
            comment_protected=args.comment_protected,
            min_chars=args.min_chars,
            rewrite_all_safe=args.rewrite_all_safe,
            dry_run=args.dry_run,
            cache_path=args.cache,
            audit_log=args.audit_log,
            report_html=args.report_html,
            model_tag=model_tag,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("xml_invariance_verified", True) else 1

    if args.command == "annotate-docx":
        raw_comments = json.loads(Path(args.comments).read_text(encoding="utf-8"))
        comments_map = {int(k): v for k, v in raw_comments.items()}
        res = attach_docx_comments(
            args.src,
            args.out,
            comments_map,
            author=args.author,
            force=args.force,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("xml_invariance_verified") else 1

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

    if args.command == "audit-crossrefs":
        res = audit_crossrefs_docx(args.docx, repetition_jaccard=args.dup_threshold)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    if args.command == "audit-bilingual":
        if args.docx:
            zh_text, en_text = extract_abstracts_from_docx(args.docx)
        elif args.zh and args.en:
            zh_text = Path(args.zh).read_text(encoding="utf-8")
            en_text = Path(args.en).read_text(encoding="utf-8")
        else:
            parser.error("audit-bilingual requires either --docx or both --zh and --en.")
            return 2
        glossary = load_glossary(args.glossary)
        res = audit_bilingual_pair(
            zh_text,
            en_text,
            glossary=glossary,
            strict_glossary=args.strict_glossary,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    if args.command == "lint-en-abstract":
        if args.en:
            en_text = Path(args.en).read_text(encoding="utf-8")
        elif args.docx:
            _, en_text = extract_abstracts_from_docx(args.docx)
        else:
            parser.error("lint-en-abstract requires either --en or --docx.")
            return 2
        res = lint_en_abstract(
            en_text,
            min_words=args.min_words,
            gate_score=args.gate_score,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    if args.command == "export-report":
        res = export_html_evidence_report(
            args.docx,
            args.out,
            before_docx=args.before_docx,
            audit_log=args.audit_log,
            canary_json=args.canary_json,
            glossary_path=args.glossary,
            expected_ref_count=args.expected_count,
            gbt7714_std=args.std,
            ban_textbooks=not args.allow_textbooks,
            strict_glossary=args.strict_glossary,
            annotate_out=args.annotate_out,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    if args.command == "audit-translation":
        res = audit_translation_docx(
            args.en,
            args.zh,
            glossary_path=args.glossary,
            strict_glossary=args.strict_glossary,
            annotate_out=args.annotate_out,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
