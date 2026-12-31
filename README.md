# eng-deai-guard

Engineering thesis AIGC de-AI guardrails, OOXML-safe `.docx` rewriter, report parser/aligner, A/B canary harness, table-prose & GB/T 7714 citation auditor, and SHA-256 provenance ledger (R05).

## Core Modules

- `eng_deai_guard/validator.py` — Zero-loss entity validator (`validate_pair`, `validate_clones`, `extract_entities`) preserving numbers, units, and domain terms across `cnki`, `cqvip`, and `en_abstract` modes.
- `eng_deai_guard/ooxml_guard.py` — OOXML-safe `.docx` inspector and rewriter (`inspect_docx`, `safe_apply_rewrites`, `verify_xml_invariance`) that classifies paragraphs as `SAFE_PROSE` or `PROTECTED` (OMML equations, fields, subscripts/superscripts, images) and enforces post-write XML invariance.
- `eng_deai_guard/safe_report_parser.py` — Safe parser for CNKI/CQVIP `.zip` and `.html` reports with anti-Zip-Slip, symlink, and archive safety guards.
- `eng_deai_guard/rhythm_profiler.py` — Zero-GPU 300–550 character cross-paragraph rhythm profiler (sentence-length CV, MATTR, consecutive opening collisions).
- `eng_deai_guard/canary_and_align.py` — Fuzzy report-to-`.docx` paragraph alignment and deterministic chapter-stratified A/B canary sampling/comparison.
- `eng_deai_guard/table_prose_audit.py` — Native `<w:tbl>` logical-grid parser (`gridSpan`/`vMerge`/`gridBefore`) that cross-checks engineering parameter tables against narrative prose.
- `eng_deai_guard/citation_audit.py` — GB/T 7714-2015/2025 citation expansion, bibliography 1-to-1 integrity checks, and textbook (`[M]`) ban enforcement.
- `eng_deai_guard/provenance.py` — Append-only JSONL SHA-256 hash-chain audit ledger and verifier.
- `eng_deai_guard/cli.py` — Unified CLI entrypoint (`python -m eng_deai_guard.cli`).

## Installation

Requires Python 3.10+ (CI tests on Python 3.12):

```bash
python -m pip install -r requirements.txt
```

## CLI Commands

Run via `python -m eng_deai_guard.cli <command> [options]`:

| Command | Description |
| --- | --- |
| `validate` | Validate original vs rewritten JSON file (`{original, rewritten}` or `{original, variants}`). Supports `--platform {cnki,cqvip,en_abstract}`, `--strict-style`, and `--max-pair-sim`. |
| `inspect-docx` | Classify every paragraph in a `.docx` file as `SAFE_PROSE` or `PROTECTED`. |
| `safe-apply` | Safely apply validated rewrites only to `SAFE_PROSE` paragraphs, with optional `--audit-log` SHA-256 JSONL ledger. |
| `parse-report` | Safely parse a CNKI/CQVIP `.zip` or `.html` report (anti-Zip-Slip). |
| `rhythm-check` | Run the zero-GPU 300–550 char cross-paragraph rhythm profiler on a `.docx` file. |
| `align-report` | Fuzzy-align CNKI/CQVIP flagged spans back to `.docx` paragraph indices (`--min-score`, default `0.30`). |
| `canary-sample` | Build a deterministic chapter-stratified 2000–3000 char A/B canary `.docx` and manifest, or extract a paired B sample via `--pair-from-manifest`. |
| `compare-canary` | Compare Before (`--before`) vs After (`--after`) official CNKI/CQVIP canary reports. |
| `verify-audit` | Verify SHA-256 hash-chain integrity of a JSONL provenance ledger (`--audit-log`). |
| `audit-tables` | Cross-check `<w:tbl>` engineering parameter tables against narrative prose (`--docx`). |
| `audit-citations` | Audit GB/T 7714-2015/2025 citations, 1-to-1 bibliography integrity, and textbook ban (`--std {2015,2025}`, `--expected-count`, `--allow-textbooks`). |

## Testing

```bash
python -m pytest -v
```

## Documentation

- [USAGE_AND_CHANGELOG.md](USAGE_AND_CHANGELOG.md) — Quickstart guide, CLI reference, and R02–R05 changelog
- [ROADMAP_KANBAN.md](ROADMAP_KANBAN.md) — Project roadmap and kanban tracker
- [SKILL_ENG_THESIS_DEAI.md](SKILL_ENG_THESIS_DEAI.md) — Engineering thesis de-AI workflow skill specification
- [QA_SELF_CHECK_REPORT.md](QA_SELF_CHECK_REPORT.md) — R05 QA self-check report
- [docs/工科毕设_AIGC降重与开源工具实战手册.md](docs/工科毕设_AIGC降重与开源工具实战手册.md) — 工科毕设 AIGC 降重与开源工具实战手册
