"""Clean-room OOXML <w:tbl> logical grid parser & Table-vs-Prose numerical consistency auditor.

Clean-room architecture synthesized from:
- mwilliamson/python-mammoth (BSD-2-Clause): walks raw OOXML <w:tbl>/<w:tr>/<w:tc>
  elements directly instead of python-docx's Row.cells (which duplicates merged cells),
  mapping w:gridSpan -> colspan and w:vMerge (restart vs continue) -> rowspan.
- dvdsosa/scientific-writing-skills (MIT): deterministic numerical & unit consistency
  auditing without LLM inference.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from docx import Document
from lxml import etree

from .ooxml_guard import W_NS, _para_text

# Engineering unit patterns (ordered longest-first for clean extraction)
KNOWN_UNITS = (
    r"W/\(m[²2]·K\)|W/\(m[²2]\*K\)|W/\(m[²2]K\)|W/m[²2]·K|"
    r"kPa|MPa|Pa|kW|MW|m[²2]|m[³3]|mm|cm|kg/s|kg/h|t/a|kg|℃|°C|%|块|根|程"
)
RE_HEADER_UNIT = re.compile(
    rf"(?:[（(\[]\s*({KNOWN_UNITS})\s*[）)\]]|/\s*({KNOWN_UNITS})\s*$)"
)
RE_NUM_WITH_OPT_UNIT = re.compile(
    rf"(?<![A-Za-z0-9_])([+-]?\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?|[+-]?\d+(?:\.\d+)?)\s*({KNOWN_UNITS})?"
)
RE_SENT_SPLIT = re.compile(r"[。！？!?；;\n]+")

UNIT_CANONICAL: Dict[str, str] = {
    "m2": "m²",
    "m^2": "m²",
    "m3": "m³",
    "°C": "℃",
    "W/(m2·K)": "W/(m²·K)",
    "W/(m2*K)": "W/(m²·K)",
    "W/(m2K)": "W/(m²·K)",
    "W/m2·K": "W/(m²·K)",
}


def canonicalize_unit(unit: Optional[str]) -> str:
    if not unit:
        return ""
    u = unit.strip()
    return UNIT_CANONICAL.get(u, u)


def _cell_text(tc_elem: etree._Element) -> str:
    parts: List[str] = []
    for p in tc_elem.findall(f"./{{{W_NS}}}p"):
        txt = _para_text(p).strip()
        if txt:
            parts.append(txt)
    return " ".join(parts).strip()


def _int_attr(elem: Optional[etree._Element], attr_name: str, default: int = 1) -> int:
    if elem is None:
        return default
    raw = elem.get(f"{{{W_NS}}}{attr_name}")
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass
class LogicalCell:
    row: int
    col: int
    rowspan: int
    colspan: int
    text: str
    is_header: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "row": self.row,
            "col": self.col,
            "rowspan": self.rowspan,
            "colspan": self.colspan,
            "text": self.text,
            "is_header": self.is_header,
        }


@dataclass
class ParsedTable:
    table_index: int
    nrows: int
    ncols: int
    cells: List[LogicalCell] = field(default_factory=list)

    def to_matrix(self) -> List[List[str]]:
        mat = [["" for _ in range(self.ncols)] for _ in range(self.nrows)]
        for c in self.cells:
            for dr in range(c.rowspan):
                for dc in range(c.colspan):
                    r, col = c.row + dr, c.col + dc
                    if 0 <= r < self.nrows and 0 <= col < self.ncols:
                        mat[r][col] = c.text
        return mat


def parse_tbl_element(tbl_elem: etree._Element, table_index: int = 0) -> ParsedTable:
    """Parse raw OOXML <w:tbl> into deduplicated LogicalCells handling gridSpan/vMerge/gridBefore."""
    rows = tbl_elem.findall(f"./{{{W_NS}}}tr")
    cells: List[LogicalCell] = []
    # Map column index -> active LogicalCell anchored above for vMerge continuation
    active_vmerge: Dict[int, LogicalCell] = {}
    max_cols = 0

    for r_idx, tr in enumerate(rows):
        trpr = tr.find(f"./{{{W_NS}}}trPr")
        is_header = (trpr is not None and trpr.find(f"./{{{W_NS}}}tblHeader") is not None) or (r_idx == 0)
        grid_before = _int_attr(trpr.find(f"./{{{W_NS}}}gridBefore") if trpr is not None else None, "val", 0)
        c_idx = max(0, grid_before)

        for tc in tr.findall(f"./{{{W_NS}}}tc"):
            tcpr = tc.find(f"./{{{W_NS}}}tcPr")
            gspan_el = tcpr.find(f"./{{{W_NS}}}gridSpan") if tcpr is not None else None
            colspan = max(1, min(63, _int_attr(gspan_el, "val", 1)))

            vmerge_el = tcpr.find(f"./{{{W_NS}}}vMerge") if tcpr is not None else None
            vmerge_val: Optional[str] = None
            if vmerge_el is not None:
                vmerge_val = vmerge_el.get(f"{{{W_NS}}}val", "continue")

            if vmerge_val == "continue" and c_idx in active_vmerge:
                anchor = active_vmerge[c_idx]
                anchor.rowspan = max(anchor.rowspan, (r_idx - anchor.row) + 1)
                c_idx += colspan
                max_cols = max(max_cols, c_idx)
                continue

            # New logical cell (normal, vMerge="restart", or orphan vMerge continue treated safely)
            cell = LogicalCell(
                row=r_idx,
                col=c_idx,
                rowspan=1,
                colspan=colspan,
                text=_cell_text(tc),
                is_header=is_header,
            )
            cells.append(cell)

            for col_slot in range(c_idx, c_idx + colspan):
                if vmerge_val == "restart":
                    active_vmerge[col_slot] = cell
                else:
                    active_vmerge.pop(col_slot, None)

            c_idx += colspan
            max_cols = max(max_cols, c_idx)

    return ParsedTable(
        table_index=table_index,
        nrows=len(rows),
        ncols=max_cols,
        cells=cells,
    )


def parse_docx_tables(docx_path: str | Path) -> List[ParsedTable]:
    """Extract all top-level <w:tbl> tables in a .docx as deduplicated logical grids."""
    doc = Document(str(docx_path))
    body = doc.element.body
    tables = body.findall(f"./{{{W_NS}}}tbl")
    return [parse_tbl_element(tbl, idx) for idx, tbl in enumerate(tables)]


def _extract_unit_from_header(header_text: str) -> str:
    m = RE_HEADER_UNIT.search(header_text or "")
    if not m:
        return ""
    raw_u = m.group(1) or m.group(2) or ""
    return canonicalize_unit(raw_u)


def _strip_header_unit(label: str) -> str:
    cleaned = RE_HEADER_UNIT.sub("", label or "")
    cleaned = re.sub(r"[（(\[].*?[）)\]]", "", cleaned)
    return re.sub(r"\s+", "", cleaned).strip("：:/ ")


def _parse_float(num_str: str) -> Optional[float]:
    try:
        return float(num_str.replace(",", ""))
    except ValueError:
        return None


def extract_table_metrics(tables: Sequence[ParsedTable]) -> List[Dict[str, Any]]:
    """Extract structured (metric_label, value, unit) records from engineering parameter tables."""
    records: List[Dict[str, Any]] = []
    for tbl in tables:
        if tbl.nrows < 2 or tbl.ncols < 2:
            continue
        mat = tbl.to_matrix()
        headers = mat[0]
        header_units = [_extract_unit_from_header(h) for h in headers]

        # Detect dedicated "单位" column if present (common in Chinese engineering parameter tables)
        unit_col_idx: Optional[int] = None
        for ci, h in enumerate(headers):
            if "单位" in h:
                unit_col_idx = ci
                break

        for r_idx in range(1, tbl.nrows):
            row = mat[r_idx]
            row_label_raw = row[0].strip()
            row_label = _strip_header_unit(row_label_raw)
            row_label_unit = _extract_unit_from_header(row_label_raw)
            row_explicit_unit = (
                canonicalize_unit(row[unit_col_idx].strip())
                if (unit_col_idx is not None and unit_col_idx < len(row))
                else ""
            )

            if len(row_label) < 2:
                continue

            for c_idx in range(1, tbl.ncols):
                if c_idx == unit_col_idx:
                    continue
                cell_val = row[c_idx].strip()
                if not cell_val:
                    continue
                m = RE_NUM_WITH_OPT_UNIT.fullmatch(cell_val)
                if not m:
                    continue
                num_str, inline_unit = m.group(1), m.group(2)
                fval = _parse_float(num_str)
                if fval is None:
                    continue
                unit = (
                    canonicalize_unit(inline_unit)
                    or row_explicit_unit
                    or header_units[c_idx]
                    or row_label_unit
                )
                records.append(
                    {
                        "table_index": tbl.table_index,
                        "row": r_idx,
                        "col": c_idx,
                        "metric": row_label,
                        "col_header": headers[c_idx].strip(),
                        "raw_value": num_str,
                        "float_value": fval,
                        "unit": unit,
                    }
                )
    return records


def audit_table_prose_consistency(
    docx_path: str | Path,
    *,
    rel_tol: float = 1e-4,
) -> Dict[str, Any]:
    """Cross-check engineering parameter tables (<w:tbl>) against narrative prose in a .docx."""
    tables = parse_docx_tables(docx_path)
    metrics = extract_table_metrics(tables)
    doc = Document(str(docx_path))

    # Build sentence-level index of prose paragraphs
    sentences: List[Tuple[int, str]] = []
    for p_idx, p in enumerate(doc.paragraphs):
        txt = _para_text(p._p).strip()
        if not txt:
            continue
        for sent in RE_SENT_SPLIT.split(txt):
            s = sent.strip()
            if len(s) >= 6:
                sentences.append((p_idx, s))

    conflicts: List[Dict[str, Any]] = []
    verified_matches: List[Dict[str, Any]] = []

    for rec in metrics:
        metric = rec["metric"]
        t_val = rec["float_value"]
        t_unit = rec["unit"]

        # Find prose sentences mentioning the exact engineering metric label
        for p_idx, sent in sentences:
            if metric not in sent:
                continue
            pos = sent.find(metric)
            # Inspect the local clause right after the metric name (up to 36 chars)
            window = sent[pos + len(metric) : pos + len(metric) + 36]
            nums = list(RE_NUM_WITH_OPT_UNIT.finditer(window))
            if not nums:
                continue

            # Take the first numeric mention immediately following the metric label
            first = nums[0]
            p_raw, p_unit_raw = first.group(1), first.group(2)
            p_val = _parse_float(p_raw)
            p_unit = canonicalize_unit(p_unit_raw)
            if p_val is None:
                continue

            same_value = abs(p_val - t_val) <= max(1e-9, abs(t_val) * rel_tol)
            unit_conflict = bool(t_unit and p_unit and t_unit != p_unit)

            if not same_value:
                conflicts.append(
                    {
                        "severity": "ERROR",
                        "type": "TABLE_PROSE_VALUE_MISMATCH",
                        "metric": metric,
                        "table_index": rec["table_index"],
                        "table_value": f"{rec['raw_value']} {t_unit}".strip(),
                        "prose_paragraph": p_idx,
                        "prose_value": f"{p_raw} {p_unit}".strip(),
                        "prose_snippet": sent[:100],
                    }
                )
            elif unit_conflict:
                conflicts.append(
                    {
                        "severity": "ERROR",
                        "type": "TABLE_PROSE_UNIT_MISMATCH",
                        "metric": metric,
                        "table_index": rec["table_index"],
                        "table_value": f"{rec['raw_value']} {t_unit}".strip(),
                        "prose_paragraph": p_idx,
                        "prose_value": f"{p_raw} {p_unit}".strip(),
                        "prose_snippet": sent[:100],
                    }
                )
            else:
                verified_matches.append(
                    {
                        "metric": metric,
                        "table_index": rec["table_index"],
                        "prose_paragraph": p_idx,
                        "value": f"{rec['raw_value']} {t_unit}".strip(),
                    }
                )

    return {
        "docx": str(docx_path),
        "table_count": len(tables),
        "extracted_table_metrics": len(metrics),
        "verified_matches_count": len(verified_matches),
        "conflict_count": len(conflicts),
        "passed": len(conflicts) == 0,
        "conflicts": conflicts,
        "verified_matches": verified_matches,
    }
