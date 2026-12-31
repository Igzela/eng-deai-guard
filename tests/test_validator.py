"""Adversarial pytest suite for eng_deai_guard.validator using BEM800 kerosene cooler fixtures."""

from eng_deai_guard.validator import extract_entities, validate_clones, validate_pair


KEROSENE_ORIG = (
    "本设计依据 GB/T 150.1~150.4—2024 与 GB/T 151—2026 完成煤油冷却器选型，"
    "最终冻结型号为 BEM800-0.4/0.3-136-4.5/25-4I [1-3]。"
    "壳体选用 Q345R（DN800×10），配置 392 根 φ25×2.5 mm 的 20# 换热管，"
    "采用 4 管程结构与 24 块单弓形折流板 [4,5]。"
    "核算设计热负荷为 1,541.66 kW，总传热系数达 448.6 W/(m²·K)，"
    "壳程压降 10.30 kPa，管壳平均壁温差 43.21 ℃ 小于 50 ℃，满足热应力要求且无需膨胀节 [12]。"
)


def test_valid_engineering_rewrite_passes_cnki_and_cqvip():
    rewritten = (
        "煤油冷却器依据 GB/T 150.1~150.4—2024 和 GB/T 151—2026 定型，"
        "型号定为 BEM800-0.4/0.3-136-4.5/25-4I [1-3]。"
        "壳体材料取 Q345R（DN800×10），管束含 392 根 φ25×2.5 mm 的 20# 钢管，"
        "按 4 管程布置并装设 24 块单弓形折流板 [4,5]。"
        "校核得热负荷 1541.66 kW，总传热系数 448.6 W/(m²·K)，"
        "壳程阻力 10.30 kPa，管壳壁温差 43.21 °C 小于 50 °C，满足条件且无需膨胀节 [12]。"
    )
    res_cnki = validate_pair(KEROSENE_ORIG, rewritten, platform="cnki", strict_style=True)
    res_cqvip = validate_pair(KEROSENE_ORIG, rewritten, platform="cqvip", strict_style=True)
    assert res_cnki.passed, f"CNKI failed: {res_cnki.hard_errors} {res_cnki.style_warnings}"
    assert res_cqvip.passed, f"CQVIP failed: {res_cqvip.hard_errors} {res_cqvip.style_warnings}"


def test_catches_one_and_two_digit_integer_tampering():
    # Tamper 4 -> 2 tube passes and 24 -> 20 baffles (AIGCkiller's len>=3 rule misses both!)
    tampered = KEROSENE_ORIG.replace("4 管程", "2 管程").replace("24 块", "20 块")
    res = validate_pair(KEROSENE_ORIG, tampered, platform="cnki")
    assert not res.passed
    joined = " ".join(res.hard_errors)
    assert "4" in joined or "24" in joined


def test_catches_grouped_citation_loss():
    tampered = KEROSENE_ORIG.replace("[1-3]", "").replace("[4,5]", "[4]")
    res = validate_pair(KEROSENE_ORIG, tampered, platform="cnki")
    assert not res.passed
    assert any("引文上标" in e for e in res.hard_errors)


def test_catches_material_grade_and_pipe_spec_corruption():
    tampered = KEROSENE_ORIG.replace("20#", "20").replace("φ25×2.5 mm", "φ38×3.0 mm")
    res = validate_pair(KEROSENE_ORIG, tampered, platform="cnki")
    assert not res.passed
    assert any("材料牌号" in e for e in res.hard_errors)
    assert any("管径规格" in e for e in res.hard_errors)


def test_catches_unit_and_sign_corruption():
    orig = "系统压力波动控制在 ±5% 以内，允许误差为 -2.03%，传热系数 448.6 W/(m²·K)。"
    tampered = "系统压力波动控制在 5% 以内，允许误差为 2.03%，传热系数 448.6 kW。"
    res = validate_pair(orig, tampered, platform="cnki")
    assert not res.passed
    assert any("物理量+单位" in e for e in res.hard_errors)


def test_catches_boundary_negation_flip():
    tampered = KEROSENE_ORIG.replace("无需膨胀节", "需要加装膨胀节")
    res = validate_pair(KEROSENE_ORIG, tampered, platform="cnki")
    assert not res.passed
    assert any("边界限定词" in e for e in res.hard_errors)


def test_en_abstract_allows_gbt_em_dash_and_temp_range_but_catches_prose_em_dash():
    orig = (
        "The kerosene cooler BEM800-0.4/0.3-136-4.5/25-4I is designed per GB/T 151—2026 "
        "and NB/T 47022 for a temperature range of 20–40 °C with 1,541.66 kW heat duty."
    )
    clean_rew = (
        "Designed under GB/T 151—2026 and NB/T 47022, the BEM800-0.4/0.3-136-4.5/25-4I "
        "kerosene cooler operates across 20–40 °C at a duty of 1,541.66 kW."
    )
    res_clean = validate_pair(orig, clean_rew, platform="en_abstract", strict_style=True)
    assert res_clean.passed, f"Unexpected EN fail: {res_clean.hard_errors} {res_clean.style_warnings}"

    bad_style = (
        "Designed under GB/T 151—2026 and NB/T 47022—a pivotal milestone—the "
        "BEM800-0.4/0.3-136-4.5/25-4I cooler operates across 20–40 °C at 1,541.66 kW."
    )
    res_bad = validate_pair(orig, bad_style, platform="en_abstract", strict_style=True)
    assert not res_bad.passed
    assert any("em/en-dash" in w for w in res_bad.style_warnings)
    assert any("pivotal" in w for w in res_bad.style_warnings)


def test_cqvip_exempts_formula_colon_and_engineering_closed_loop():
    orig = "控制器采用闭环反馈调节流量，计算依据 GB/T 151—2026，式中：Re 达到 1.2×10^4。"
    rew = "该系统通过闭环反馈稳定流量，按 GB/T 151—2026 校核，式中：Re 为 1.2×10^4。"
    res = validate_pair(orig, rew, platform="cqvip", strict_style=True)
    assert res.passed, f"Formula colon or 闭环 falsely flagged: {res.hard_errors} {res.style_warnings}"


def test_cqvip_flags_question_mark_and_cliches():
    orig = "传热系数达到 448.6 W/(m²·K)，换热面积裕量为 +28.46%，满足设计要求。"
    bad = "综上所述，传热系数为什么能达到 448.6 W/(m²·K)？因为换热面积裕量有 +28.46%，满足设计要求。"
    res = validate_pair(orig, bad, platform="cqvip", strict_style=True)
    assert not res.passed
    assert any("问号" in w for w in res.style_warnings)
    assert any("综上所述" in w for w in res.style_warnings)


def test_clone_matrix_diversity_gate():
    orig = "壳程设计压力 0.4 MPa，管程设计压力 0.3 MPa，空重 4,517.4 kg，满足 GB/T 150.1~150.4—2024。"
    v1 = "按 GB/T 150.1~150.4—2024，该设备壳程压力 0.4 MPa，管程压力 0.3 MPa，整机空重 4,517.4 kg，满足工况。"
    v2 = "按 GB/T 150.1~150.4—2024，该设备壳程压力 0.4 MPa，管程压力 0.3 MPa，设备空重 4,517.4 kg，满足工况。"
    report = validate_clones(orig, [v1, v2], platform="cqvip", max_pair_sim=0.78)
    assert not report["passed"]
    assert len(report["similarity_violations"]) == 1


def test_shielding_preserves_markdown_links_distinct_from_citations():
    inv = extract_entities("参考 [1-3] 及 [官网](https://example.com) 的 20# 钢数据。")
    assert inv.citations == {"[1-3]": 1}
    assert inv.materials == {"20#": 1}
