"""Adversarial pytest suite for eng_deai_guard.canary_and_align (alignment & A/B Canary)."""

from pathlib import Path

from docx import Document
from lxml import etree

from eng_deai_guard.canary_and_align import (
    align_report_to_docx,
    build_canary_sample,
    compare_canary_reports,
    extract_paired_canary,
)
from eng_deai_guard.ooxml_guard import M_NS
from tests.test_ooxml_guard import _build_engineering_docx


def _build_multi_chapter_thesis(path: Path) -> Path:
    doc = Document()

    doc.add_heading("目录", level=1)
    doc.add_paragraph("第一章 绪论……1" * 8)

    chapters = [
        (
            "第一章 绪论",
            "年产198000吨煤油冷却器是炼化装置常减压工序的关键换热设备，本课题依据 GB/T 151—2026 与 GB/T 150.1~150.4—2024 开展固定管板式换热器工艺及机械设计，优选型号 BEM800-0.4/0.3-136-4.5/25-4I，有效满足液-液显热冷却工况要求[1-3]。",
        ),
        (
            "第二章 工艺热力与压降核算",
            "经热力平衡计算，设计热负荷为 1,541.66 kW，壳程走冷却水、管程走煤油，共布置 392 根 φ25×2.5 mm × 4,500 mm 的 20# 无缝钢管，分 4 管程并设 24 块单弓形折流板，核算总传热系数 K=448.6 W/(m²·K)，实际面积 136.08 m² 裕量达 +28.46%，壳程压降 33.46 kPa、管程压降 10.30 kPa，出口煤油温度 43.21 ℃ 低于 50 ℃ 上限[4,5]。",
        ),
        (
            "第三章 机械强度与附件选型",
            "壳体与管箱筒体采用 Q345R 低合金钢板，配 EHA800×10 标准椭圆形封头，经温差应力校核确认无需膨胀节；总长 5,690 mm，设备空重 4,517.4 kg，接管法兰、管板与鞍式支座分别按 HG/T 20592、NB/T 47022、NB/T 47065.1 与 TSG 21 规范完成强度及 Zick 稳定性复核。",
        ),
    ]

    for ch_title, base_sent in chapters:
        doc.add_heading(ch_title, level=1)
        for i in range(6):
            doc.add_paragraph(f"（工况校核分段 {i + 1}）{base_sent} 本段补充记录设计边界与制造验收公差，确保装配尺寸链与换热效率稳定可靠。")

        # Inject a PROTECTED OMML paragraph in every chapter to confirm sampler skips it!
        p_math = doc.add_paragraph("该章节核心传热校核方程如下所示，严禁抽入纯文本 Canary 样本：")
        omath = etree.SubElement(p_math._p, f"{{{M_NS}}}oMath")
        mr = etree.SubElement(omath, f"{{{M_NS}}}r")
        mt = etree.SubElement(mr, f"{{{M_NS}}}t")
        mt.text = "Q = K * A * dTm"

    doc.add_heading("参考文献", level=1)
    doc.add_paragraph("[1] Li et al. Heat transfer analysis of shell-and-tube kerosene coolers. Energies, 2025, 18(18): 4955. " * 3)

    doc.save(str(path))
    return path


def test_align_report_to_docx_matches_safe_and_flags_protected_omml(tmp_path: Path):
    src = _build_engineering_docx(tmp_path / "thesis.docx")
    # Simulate CNKI HTML report with whitespace/punctuation drift on paragraph 0 and paragraph 1 (OMML).
    html_report = tmp_path / "cnki_report.html"
    html_report.write_text(
        """
        <html><body>
          <span class="span-ai">煤油冷却器依据GB/T151—2026选用Q345R壳体与24块折流板[1-3]满足4管程传热要求[4,5]</span>
          <span style="color: #e67e22;">由传热方程可得热负荷 Q=K A Δt_m</span>
          <span class="span-ai">完全不存在于论文中的一段无关营销文字内容</span>
        </body></html>
        """,
        encoding="utf-8",
    )

    res = align_report_to_docx(html_report, src)
    assert res["matched_count"] == 2
    assert res["unmatched_count"] == 1
    assert res["safe_target_paragraphs"] == [0]
    assert res["protected_target_paragraphs"] == [1]

    by_para = {a["paragraph_index"]: a for a in res["alignments"]}
    assert by_para[0]["action"] == "AUTO_REWRITE_CANDIDATE"
    assert by_para[1]["action"] == "MANUAL_REVIEW_PROTECTED"
    assert "omml_inline_equation" in by_para[1]["protection_reasons"]


def test_build_canary_sample_is_chapter_stratified_deterministic_and_pairable(tmp_path: Path):
    src = _build_multi_chapter_thesis(tmp_path / "full_thesis.docx")
    out_a = tmp_path / "canary_A.docx"
    manifest_path = tmp_path / "canary_manifest.json"

    m1 = build_canary_sample(src, out_a, manifest_out=manifest_path, target_chars=2500, seed=42)
    m2 = build_canary_sample(src, tmp_path / "canary_A_dup.docx", target_chars=2500, seed=42)

    assert m1["in_target_range"] is True
    assert 2000 <= m1["total_chars"] <= 3000
    assert m1["selected_para_indices"] == m2["selected_para_indices"]
    assert m1["sample_sha256"] == m2["sample_sha256"]
    # Must span all 3 body chapters and skip 目录 / 参考文献 / OMML paragraphs
    assert len(m1["chapter_breakdown"]) == 3
    assert "目录" not in m1["chapter_breakdown"]
    assert "参考文献" not in m1["chapter_breakdown"]

    # Verify paired extraction after rewriting keeps exact paragraph count
    out_b = tmp_path / "canary_B.docx"
    paired = extract_paired_canary(src, manifest_path, out_b)
    assert paired["matched_indices"] == len(m1["selected_para_indices"])
    assert paired["missing_indices"] == []
    assert out_b.exists()


def test_compare_canary_reports_computes_exact_layer2_drop(tmp_path: Path):
    before = tmp_path / "before.html"
    after = tmp_path / "after.html"

    before.write_text(
        """
        <html><body>
          <span class="span-ai">综上所述，本煤油冷却器设计方案具有显著的工程应用价值与可靠性。</span>
          <span class="span-ai">值得注意的是，折流板间距优化能够有效降低壳程流动压降损失。</span>
          <span style="color: #e67e22;">由此可见，传热面积裕量满足长期运行结垢补偿需求。</span>
        </body></html>
        """,
        encoding="utf-8",
    )
    after.write_text(
        """
        <html><body>
          <span style="color: #e67e22;">由此可见，传热面积裕量满足长期运行结垢补偿需求。</span>
        </body></html>
        """,
        encoding="utf-8",
    )

    cmp_res = compare_canary_reports(before, after)
    assert cmp_res["before"]["red_count"] == 2
    assert cmp_res["after"]["red_count"] == 0
    assert cmp_res["delta"]["red_black_conversion_rate"] == 1.0
    assert cmp_res["delta"]["flagged_char_reduction_rate"] > 0.60
    assert cmp_res["verdict"] == "EFFECTIVE_DROP"
