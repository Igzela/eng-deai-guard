"""Adversarial pytest suite for eng_deai_guard.rhythm_profiler (zero-GPU cadence proxy)."""

from eng_deai_guard.rhythm_profiler import (
    compute_mattr,
    consecutive_opening_collisions,
    profile_cross_paragraph_windows,
    sentence_length_cv,
)


def test_monotone_ai_cadence_triggers_low_cv_flag():
    # Six nearly identical-length sentences (~24-26 chars each) -> CV well below 0.30
    monotone_para = (
        "该煤油冷却器壳体材料选取优质低合金钢以保障承压能力。"
        "其换热管束采用正三角形紧凑排列方式以提升整体传热系数。"
        "同时折流板间距经过热力核算确定以降低壳程流动阻力损失。"
        "管板与换热管采用强度胀加贴胀工艺确保长期运行密封可靠。"
        "经核算总传热系数与有效面积均留有合理裕量满足工艺指标。"
        "因此该固定管板换热器结构方案在工程应用中具备良好可行性。"
    )
    cv = sentence_length_cv(monotone_para)
    assert cv is not None
    assert cv < 0.15

    res = profile_cross_paragraph_windows([monotone_para, monotone_para])
    assert res["flagged_window_count"] >= 1
    assert any("CV=" in f for w in res["flagged_windows"] for f in w["flags"])


def test_varied_human_engineering_cadence_passes_cv_check():
    human_para = (
        "BEM800-0.4/0.3-136-4.5/25-4I 壳体取 Q345R，封头选 EHA800×10。"
        "为什么不加膨胀节？"
        "核算表明壳壁与管壁温差应力仍在 GB/T 151—2026 许用范围内，且温差控制余量充足，因此无需设置膨胀节，直接采用固定管板结构可显著降低制造与检修成本。"
        "管程共 4 程、392 根 φ25×2.5 mm × 4,500 mm 的 20# 钢管。"
        "经工艺校核，热负荷 1,541.66 kW 对应总传热系数 K=448.6 W/(m²·K)，实际面积 136.08 m² 较理论值高出 +28.46%，壳程与管程压降分别停在 33.46 kPa 和 10.30 kPa，出口煤油温度 43.21 ℃ 低于 50 ℃ 上限。"
    )
    cv = sentence_length_cv(human_para)
    assert cv is not None
    assert cv >= 0.35

    res = profile_cross_paragraph_windows([human_para])
    assert res["flagged_window_count"] == 0


def test_mattr_distinguishes_repetitive_vs_diverse_text():
    repetitive = "换热器设计需要考虑传热效率与压降。" * 12
    diverse = (
        "依据 GB/T 150.1~150.4—2024 与 GB/T 151—2026，本项目完成年产 198000 吨煤油冷却器工艺及机械强度校核。"
        "主体选用 Q345R 筒体、EHA800×10 椭圆形封头、20# 无缝换热管及 24 块单弓形折流板，总长 5,690 mm，空重 4,517.4 kg。"
        "配套法兰与鞍座分别按 NB/T 47022、HG/T 20592 和 NB/T 47065.1 选型，满足 TSG 21 监管要求。"
    )
    assert compute_mattr(repetitive, window=25) < compute_mattr(diverse, window=25)


def test_consecutive_opening_collisions_detected():
    paras = [
        "本文针对煤油冷却器壳体壁厚进行了计算与校核。",
        "本文针对折流板缺口率与间距进行了灵敏度分析。",
        "本文针对管板应力与拉脱力开展了有限元复核。",
        "此外，对支座载荷分布进行了补充校核。",
    ]
    alerts = consecutive_opening_collisions(paras, prefix_len=4, min_run=3)
    assert len(alerts) == 1
    assert alerts[0]["shared_prefix"] == "本文针对"
    assert alerts[0]["paragraph_indices"] == [0, 1, 2]


def test_thesis_outline_window_is_exempt_from_cv_alert():
    outline = (
        "本文共分为五章展开煤油冷却器设计与校核。"
        "第一章主要介绍课题背景与煤油冷却器发展现状。"
        "第二章主要完成工艺热力计算与流动压降校核。"
        "第三章主要开展壳体封头与管板机械强度设计。"
        "第四章主要依据规范完成法兰鞍座等附件选型。"
        "第五章主要总结全套图纸参数与工程应用价值。"
    )
    res = profile_cross_paragraph_windows([outline])
    assert res["flagged_window_count"] == 0
