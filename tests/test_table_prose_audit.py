"""Adversarial pytest suite for eng_deai_guard.table_prose_audit (<w:tbl> & table-vs-prose)."""

from pathlib import Path

from docx import Document

from eng_deai_guard.table_prose_audit import (
    audit_table_prose_consistency,
    parse_docx_tables,
)


def _build_kerosene_cooler_table_docx(
    path: Path,
    *,
    prose_area: str = "136.08 m²",
    prose_dp: str = "33.46 kPa",
    prose_baffles: str = "24 块",
) -> Path:
    doc = Document()
    doc.add_heading("第二章 工艺热力核算", level=1)
    doc.add_paragraph(
        f"经核算，BEM800-0.4/0.3-136-4.5/25-4I 煤油冷却器设计热负荷为 1,541.66 kW，"
        f"有效换热面积为 {prose_area}，壳程压降为 {prose_dp}，配置折流板数量为 {prose_baffles}。"
    )

    # Parameter table with dedicated 单位 column and a merged header/category cell
    tbl = doc.add_table(rows=5, cols=3)
    headers = ["参数名称", "设计值", "单位"]
    for ci, h in enumerate(headers):
        tbl.cell(0, ci).text = h

    rows_data = [
        ("设计热负荷", "1,541.66", "kW"),
        ("有效换热面积", "136.08", "m²"),
        ("壳程压降", "33.46", "kPa"),
        ("折流板数量", "24", "块"),
    ]
    for ri, (name, val, unit) in enumerate(rows_data, start=1):
        tbl.cell(ri, 0).text = name
        tbl.cell(ri, 1).text = val
        tbl.cell(ri, 2).text = unit

    doc.save(str(path))
    return path


def test_parse_docx_tables_handles_gridspan_and_vmerge_without_duplicates(tmp_path: Path):
    doc = Document()
    tbl = doc.add_table(rows=3, cols=3)
    # Horizontal merge on row 0 cols 0..1 (gridSpan=2)
    tbl.cell(0, 0).merge(tbl.cell(0, 1))
    tbl.cell(0, 0).text = "换热器工艺参数"
    tbl.cell(0, 2).text = "数值 (kW)"
    # Vertical merge on col 0 rows 1..2 (vMerge restart -> continue)
    tbl.cell(1, 0).merge(tbl.cell(2, 0))
    tbl.cell(1, 0).text = "热负荷"
    tbl.cell(1, 1).text = "设计值"
    tbl.cell(1, 2).text = "1,541.66"
    tbl.cell(2, 1).text = "校核值"
    tbl.cell(2, 2).text = "1,541.66"

    p = tmp_path / "merged_tbl.docx"
    doc.save(str(p))

    parsed = parse_docx_tables(p)
    assert len(parsed) == 1
    t0 = parsed[0]
    assert t0.nrows == 3 and t0.ncols == 3
    # 9 physical grid slots collapsed into 7 unique logical cells (NOT 9 duplicates!)
    assert len(t0.cells) == 7
    top_left = [c for c in t0.cells if c.row == 0 and c.col == 0][0]
    assert top_left.colspan == 2
    v_anchor = [c for c in t0.cells if c.row == 1 and c.col == 0][0]
    assert v_anchor.rowspan == 2


def test_table_prose_audit_passes_when_table_and_prose_agree(tmp_path: Path):
    docx_p = _build_kerosene_cooler_table_docx(tmp_path / "ok_table.docx")
    res = audit_table_prose_consistency(docx_p)
    assert res["passed"] is True
    assert res["conflict_count"] == 0
    assert res["verified_matches_count"] == 4


def test_table_prose_audit_catches_value_and_unit_contradictions(tmp_path: Path):
    docx_p = _build_kerosene_cooler_table_docx(
        tmp_path / "bad_table.docx",
        prose_area="136.8 m²",     # value drift: 136.08 vs 136.8
        prose_dp="33.46 MPa",      # unit mismatch: kPa vs MPa
        prose_baffles="20 块",     # small integer drift: 24 vs 20
    )
    res = audit_table_prose_consistency(docx_p)
    assert res["passed"] is False
    assert res["conflict_count"] == 3
    types = {c["metric"]: c["type"] for c in res["conflicts"]}
    assert types["有效换热面积"] == "TABLE_PROSE_VALUE_MISMATCH"
    assert types["壳程压降"] == "TABLE_PROSE_UNIT_MISMATCH"
    assert types["折流板数量"] == "TABLE_PROSE_VALUE_MISMATCH"
