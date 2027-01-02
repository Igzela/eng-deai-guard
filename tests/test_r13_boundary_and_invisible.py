"""Tests for R13 UTF-8 zlib compression ratio, symmetric NCD boundary drift,
and invisible/zero-width character hygiene audit."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document

from eng_deai_guard.cli import main as cli_main
from eng_deai_guard.html_evidence_report import build_audit_comments_map, collect_full_audit_bundle
from eng_deai_guard.rhythm_profiler import (
    audit_invisible_chars,
    compute_zlib_ratio_utf8,
    profile_cross_paragraph_windows,
    symmetric_ncd,
)


def test_zlib_ratio_distinguishes_templated_ai_vs_varied_engineering_prose():
    templated = (
        "综上所述，通过合理优化换热器结构参数可以显著提升整体换热性能与运行可靠性。"
        "综上所述，通过合理优化换热器结构参数可以显著提升整体换热性能与运行可靠性。"
        "综上所述，通过合理优化换热器结构参数可以显著提升整体换热性能与运行可靠性。"
        "综上所述，通过合理优化换热器结构参数可以显著提升整体换热性能与运行可靠性。"
        "综上所述，通过合理优化换热器结构参数可以显著提升整体换热性能与运行可靠性。"
    )
    varied = (
        "煤油自壳程入口进入 BEM800-0.4/0.3-136-4.5/25-4I 冷却器，经 24 块弓形折流板引导横向冲刷 392 根 φ25×2.5 mm 换热管。"
        "热负荷 1,541.66 kW 校核表明，总传热系数达 448.6 W/(m²·K)，实际面积 136.08 m² 保留 +28.46% 裕度。"
        "管壳壁温差为 43.21 ℃，低于 GB/T 151—2026 限值 50 ℃，故无需设置膨胀节。"
        "压降计算显示管程 33.46 kPa、壳程 10.30 kPa，均满足工艺泵送余量，最终采用 Q345R 筒体与 EHA800×10 椭圆封头。"
    )
    z_ai = compute_zlib_ratio_utf8(templated)
    z_human = compute_zlib_ratio_utf8(varied)
    assert z_ai < 0.35
    assert z_human > 0.55
    assert z_ai < z_human


def test_symmetric_ncd_detects_structural_clone_and_boundary_drift():
    win_ai_1 = (
        "在管壳式换热器的工程设计过程中，合理选择结构参数对提升设备性能具有至关重要的意义。"
        "在管壳式换热器的工程设计过程中，合理选择折流板间距对降低壳程压降具有至关重要的意义。"
        "在管壳式换热器的工程设计过程中，合理校核壁温差对保障运行安全具有至关重要的意义。"
        "在管壳式换热器的工程设计过程中，合理核算面积裕度对控制制造成本具有至关重要的意义。"
        "在管壳式换热器的工程设计过程中，合理校核水压试验对验证承压强度具有至关重要的意义。"
    )
    win_ai_1 = win_ai_1 + win_ai_1
    win_ai_2 = win_ai_1.replace("管壳式换热器", "煤油冷却器")
    win_human = (
        "按 GB/T 150.3—2024 对 Q345R 筒体与 EHA800×10 椭圆封头进行内压强度校核：设计压力 0.4 MPa，腐蚀裕量取 2 mm，焊缝系数 0.85。"
        "计算厚度仅 1.9 mm，综合制造刚度与钢板负偏差圆整至名义壁厚 10 mm。接管开孔采用补强圈法验算，煤油进出口法兰按 HG/T 20592 选配 PN16 突面长颈对焊法兰。"
        "鞍式支座依据 NB/T 47065.1 布置于封头切线内侧 550 mm 处，满水总重 4,517.4 kg 校核周向应力与鞍座有效截面均留足安全系数。"
        "管板与 20# 换热管采用强度焊加贴胀工艺，水压试验按 TSG 21 执行，壳程试验压力 0.50 MPa、管程 0.38 MPa 保压 30 分钟无渗漏。"
        "此外，折流板缺口率取 25% 呈上下交错排布，防冲板按 GB/T 151—2026 设于壳程入口正下方，有效削减煤油高速冲刷诱发的管束流体弹性失稳。"
    )
    # Symmetric property
    assert abs(symmetric_ncd(win_ai_1, win_ai_2) - symmetric_ncd(win_ai_2, win_ai_1)) < 1e-9
    # Near-clone windows have low NCD
    assert symmetric_ncd(win_ai_1, win_ai_2) < 0.55
    # Distinct human window has high NCD relative to templated AI window
    assert symmetric_ncd(win_ai_1, win_human) > 0.70

    res = profile_cross_paragraph_windows([win_ai_1, win_ai_2, win_human])
    assert res["window_count"] == 3
    assert len(res["boundary_drifts"]) >= 2
    all_reasons = " ".join(r for bd in res["boundary_drifts"] for r in bd["reasons"])
    assert "结构同构度过高" in all_reasons
    assert "压缩率骤变" in all_reasons


def test_audit_invisible_chars_catches_zwsp_bom_and_soft_hyphen():
    paras = [
        "正常工科段落：BEM800-0.4/0.3-136-4.5/25-4I 换热面积 136.08 m²。",
        "复制残留\u200b零宽空格与\u200d连接符，还有\u00ad软连字符和\ufeffBOM。",
    ]
    alerts = audit_invisible_chars(paras)
    assert len(alerts) == 1
    assert alerts[0]["paragraph_index"] == 1
    assert alerts[0]["total_count"] == 4
    assert "U+200B(ZWSP)" in alerts[0]["codepoints"]
    assert "U+00AD(SHY)" in alerts[0]["codepoints"]


def test_invisible_chars_and_boundary_drift_wire_into_report_comments_and_cli(tmp_path: Path, capsys):
    docx_path = tmp_path / "dirty_zwsp.docx"
    doc = Document()
    doc.add_paragraph("煤油冷却器\u200b设计热负荷 1,541.66 kW，采用 24 块折流板。")
    doc.save(str(docx_path))

    bundle = collect_full_audit_bundle(docx_path)
    assert bundle["rhythm"]["invisible_char_count"] == 1
    assert bundle["statuses"]["rhythm"] == "WARN"

    cmap = build_audit_comments_map(bundle)
    assert 0 in cmap
    assert any("INVISIBLE_CHAR" in note for note in cmap[0])

    rc = cli_main(["rhythm-check", "--docx", str(docx_path)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["invisible_char_count"] == 1
