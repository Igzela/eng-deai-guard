"""Clean-room engineering thesis AIGC de-AI guard, OMML-safe writer, report aligner, table/citation auditor & provenance ledger."""

from .canary_and_align import (
    align_report_to_docx,
    build_canary_sample,
    compare_canary_reports,
    extract_paired_canary,
)
from .citation_audit import audit_citations_docx, expand_citation_group
from .ooxml_guard import (
    ParagraphSafetyReport,
    inspect_docx,
    safe_apply_rewrites,
    verify_xml_invariance,
)
from .provenance import append_event, sha256_file, verify_chain
from .rhythm_profiler import (
    compute_mattr,
    consecutive_opening_collisions,
    profile_cross_paragraph_windows,
    sentence_length_cv,
)
from .safe_report_parser import (
    FlaggedSpan,
    UnsafeArchiveError,
    classify_highlight_rgb,
    parse_html_report,
    parse_report_path,
    safe_extract_zip,
    to_rgb01,
)
from .table_prose_audit import (
    LogicalCell,
    ParsedTable,
    audit_table_prose_consistency,
    extract_table_metrics,
    parse_docx_tables,
)
from .validator import (
    EntityInventory,
    ValidationResult,
    extract_entities,
    validate_clones,
    validate_pair,
)

__all__ = [
    "EntityInventory",
    "FlaggedSpan",
    "LogicalCell",
    "ParagraphSafetyReport",
    "ParsedTable",
    "UnsafeArchiveError",
    "ValidationResult",
    "align_report_to_docx",
    "append_event",
    "audit_citations_docx",
    "audit_table_prose_consistency",
    "build_canary_sample",
    "classify_highlight_rgb",
    "compare_canary_reports",
    "compute_mattr",
    "consecutive_opening_collisions",
    "expand_citation_group",
    "extract_entities",
    "extract_paired_canary",
    "extract_table_metrics",
    "inspect_docx",
    "parse_docx_tables",
    "parse_html_report",
    "parse_report_path",
    "profile_cross_paragraph_windows",
    "safe_apply_rewrites",
    "safe_extract_zip",
    "sentence_length_cv",
    "sha256_file",
    "to_rgb01",
    "validate_clones",
    "validate_pair",
    "verify_chain",
    "verify_xml_invariance",
]
