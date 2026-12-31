"""Adversarial pytest suite for eng_deai_guard.safe_report_parser (anti-Zip-Slip & color extraction)."""

from pathlib import Path
import stat
import zipfile

import pytest

from eng_deai_guard.safe_report_parser import (
    UnsafeArchiveError,
    classify_highlight_rgb,
    parse_html_report,
    parse_report_path,
    safe_extract_zip,
    to_rgb01,
)


def _write_zip(zip_path: Path, entries: list[tuple[str, bytes, int | None]]) -> Path:
    with zipfile.ZipFile(str(zip_path), "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data, mode in entries:
            zi = zipfile.ZipInfo(name)
            if mode is not None:
                zi.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(zi, data)
    return zip_path


def test_rejects_zip_slip_parent_traversal(tmp_path: Path):
    evil_zip = _write_zip(
        tmp_path / "evil_slip.zip",
        [("../../evil.html", b"<p>pwned</p>", stat.S_IFREG | 0o644)],
    )
    with pytest.raises(UnsafeArchiveError, match="Parent traversal"):
        with safe_extract_zip(evil_zip):
            pass


def test_rejects_symlink_inside_zip(tmp_path: Path):
    sym_zip = _write_zip(
        tmp_path / "evil_symlink.zip",
        [("report/link.html", b"/etc/passwd", stat.S_IFLNK | 0o777)],
    )
    with pytest.raises(UnsafeArchiveError, match="Symlink"):
        with safe_extract_zip(sym_zip):
            pass


def test_rejects_windows_reserved_filename(tmp_path: Path):
    win_zip = _write_zip(
        tmp_path / "evil_win.zip",
        [("report/CON.html", b"<p>reserved</p>", stat.S_IFREG | 0o644)],
    )
    with pytest.raises(UnsafeArchiveError, match="Windows reserved"):
        with safe_extract_zip(win_zip):
            pass


def test_rejects_streaming_size_limit_exceeded(tmp_path: Path):
    big_zip = _write_zip(
        tmp_path / "big.zip",
        [("report.html", b"A" * 4096, stat.S_IFREG | 0o644)],
    )
    with pytest.raises(UnsafeArchiveError, match="size"):
        with safe_extract_zip(big_zip, max_single_bytes=1024):
            pass


def test_colorspace_normalization_and_highlight_classification():
    # 24-bit integer red (#e60012)
    rgb_red = to_rgb01(0xE60012)
    assert classify_highlight_rgb(rgb_red) == "red"

    # CMYK pure red/orange (0, 0.9, 0.9, 0) -> RGB (1.0, 0.1, 0.1)
    rgb_cmyk = to_rgb01((0.0, 0.9, 0.9, 0.0))
    assert classify_highlight_rgb(rgb_cmyk) == "red"

    # Orange text RGB (230, 120, 20)
    rgb_orange = to_rgb01((230, 120, 20))
    assert classify_highlight_rgb(rgb_orange) == "orange"

    # Soft pink/red background (#ffcccc)
    rgb_bg = to_rgb01(0xFFCCCC)
    assert classify_highlight_rgb(rgb_bg, is_background=True) == "red"

    # Normal dark gray text should not be flagged
    assert classify_highlight_rgb(to_rgb01((0.2, 0.2, 0.2))) is None


def test_parse_cnki_cqvip_html_and_zip_archive(tmp_path: Path):
    html = """
    <html><body>
      <p>
        <span class="span-ai">综上所述，BEM800-0.4/0.3-136-4.5/25-4I 煤油冷却器展现出卓越的换热性能。</span>
        <span style="color: #e67e22;">该设备依据 GB/T 151—2026 配置 24 块弓形折流板与 4 管程结构。</span>
        <span style="color: #333333;">正常黑色文字不应被提取进入标红列表。</span>
      </p>
      <p style="background-color: #ffd6d6;">由此可见，壳程压降 33.46 kPa 显著低于许用值，满足设计要求。</p>
    </body></html>
    """.encode("utf-8")

    spans = parse_html_report(html.decode("utf-8"), source_name="cnki.html")
    assert len(spans) == 3
    assert [s.level for s in spans] == ["red", "orange", "red"]
    assert "BEM800-0.4/0.3-136-4.5/25-4I" in spans[0].text

    report_zip = _write_zip(
        tmp_path / "official_report.zip",
        [("cnki/detail.html", html, stat.S_IFREG | 0o644)],
    )
    parsed = parse_report_path(report_zip)
    assert parsed["red_count"] == 2
    assert parsed["orange_count"] == 1
    assert parsed["scanned_files"] == ["cnki/detail.html"]
