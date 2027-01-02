"""Fail-closed safe ZIP report extractor and CNKI/CQVIP HTML/color red-span parser.

Clean-room invariants synthesized from safe_unzip (MIT/Apache-2.0) and pdfplumber (MIT):
1. Anti-Zip-Slip: rejects NUL, backslashes, absolute paths, '..' segments, Windows
   reserved device names, excessive depth, and verifies Path.is_relative_to(base).
2. Anti-Zip-Bomb: enforces max file count, max single-file size, max total extracted
   bytes, compression-ratio cap, and 64 KiB streaming reads (never extractall/read).
3. Anti-Symlink & TOCTOU: rejects Unix symlinks/special files and opens targets with
   exclusive creation ('xb') inside an auto-cleaning TemporaryDirectory.
4. Unified colorspace conversion (RGB / CMYK / Gray / 24-bit int -> [0, 1] RGB) and
   red/orange highlight classification for CNKI/CQVIP report spans.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
from typing import Dict, Iterator, List, Optional, Sequence, Tuple, Union
import zipfile

from bs4 import BeautifulSoup

DEFAULT_MAX_FILES = 500
DEFAULT_MAX_SINGLE_BYTES = 50 * 1024 * 1024  # 50 MiB
DEFAULT_MAX_TOTAL_BYTES = 200 * 1024 * 1024  # 200 MiB
DEFAULT_MAX_RATIO = 100.0
DEFAULT_MAX_DEPTH = 10
STREAM_CHUNK_BYTES = 64 * 1024

ALLOWED_REPORT_SUFFIXES = frozenset(
    {
        ".html",
        ".htm",
        ".pdf",
        ".css",
        ".js",
        ".txt",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".svg",
        ".json",
        ".xml",
    }
)

WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


class UnsafeArchiveError(ValueError):
    """Raised when a ZIP report violates fail-closed security invariants."""


def _validate_zip_member_path(name: str, max_depth: int = DEFAULT_MAX_DEPTH) -> PurePosixPath:
    if not name or "\x00" in name:
        raise UnsafeArchiveError(f"Invalid empty or NUL member name: {name!r}")
    if "\\" in name:
        raise UnsafeArchiveError(f"Backslash path separator rejected: {name!r}")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise UnsafeArchiveError(f"Absolute path rejected: {name!r}")

    pure = PurePosixPath(name)
    parts = [p for p in pure.parts if p not in ("", ".")]
    if not parts:
        raise UnsafeArchiveError(f"Degenerate member path rejected: {name!r}")
    if len(parts) > max_depth:
        raise UnsafeArchiveError(f"Path depth exceeds {max_depth}: {name!r}")
    for part in parts:
        if part == "..":
            raise UnsafeArchiveError(f"Parent traversal ('..') rejected: {name!r}")
        stem = part.split(".", 1)[0].upper()
        if stem in WINDOWS_RESERVED_NAMES:
            raise UnsafeArchiveError(f"Windows reserved filename rejected: {name!r}")
    return PurePosixPath(*parts)


def _is_symlink_or_special(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0o170000
    if mode == 0:
        return False
    if stat.S_ISLNK(mode):
        return True
    if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
        return True
    return False


@contextmanager
def safe_extract_zip(
    zip_path: str | Path,
    *,
    max_files: int = DEFAULT_MAX_FILES,
    max_single_bytes: int = DEFAULT_MAX_SINGLE_BYTES,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
    max_ratio: float = DEFAULT_MAX_RATIO,
    max_depth: int = DEFAULT_MAX_DEPTH,
    allowed_suffixes: Optional[frozenset[str]] = ALLOWED_REPORT_SUFFIXES,
) -> Iterator[Path]:
    """Fail-closed ZIP extractor yielding an auto-cleaned temporary directory."""
    with tempfile.TemporaryDirectory(prefix="eng_deai_report_") as tmp:
        base_dir = Path(tmp).resolve()
        total_written = 0

        with zipfile.ZipFile(str(zip_path), "r") as zf:
            infos = zf.infolist()
            if len(infos) > max_files:
                raise UnsafeArchiveError(
                    f"Archive contains {len(infos)} entries (limit {max_files})"
                )

            for info in infos:
                if info.flag_bits & 0x1:
                    raise UnsafeArchiveError(f"Encrypted ZIP entry rejected: {info.filename!r}")
                if _is_symlink_or_special(info):
                    raise UnsafeArchiveError(
                        f"Symlink or special file rejected: {info.filename!r}"
                    )

                rel = _validate_zip_member_path(info.filename, max_depth=max_depth)
                target = (base_dir / Path(*rel.parts)).resolve()
                if not target.is_relative_to(base_dir):
                    raise UnsafeArchiveError(f"Zip Slip target escapes base dir: {info.filename!r}")

                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue

                if allowed_suffixes is not None:
                    suffix = target.suffix.lower()
                    if suffix not in allowed_suffixes:
                        continue

                if info.file_size > max_single_bytes:
                    raise UnsafeArchiveError(
                        f"Entry {info.filename!r} declared size {info.file_size} > {max_single_bytes}"
                    )
                if (
                    info.compress_size > 0
                    and info.file_size > 1024 * 1024
                    and (info.file_size / info.compress_size) > max_ratio
                ):
                    raise UnsafeArchiveError(
                        f"Suspicious compression ratio on {info.filename!r}"
                    )

                target.parent.mkdir(parents=True, exist_ok=True)
                entry_written = 0
                with zf.open(info, "r") as src, open(target, "xb") as dst:
                    while True:
                        chunk = src.read(STREAM_CHUNK_BYTES)
                        if not chunk:
                            break
                        entry_written += len(chunk)
                        total_written += len(chunk)
                        if entry_written > max_single_bytes:
                            raise UnsafeArchiveError(
                                f"Streaming size exceeded limit on {info.filename!r}"
                            )
                        if total_written > max_total_bytes:
                            raise UnsafeArchiveError(
                                f"Total extracted bytes exceeded limit ({max_total_bytes})"
                            )
                        dst.write(chunk)

        yield base_dir


ColorInput = Union[None, int, float, Sequence[float]]


def to_rgb01(color: ColorInput) -> Optional[Tuple[float, float, float]]:
    """Normalize RGB/CMYK/Gray/24-bit sRGB integer color to [0.0, 1.0] RGB tuple."""
    if color is None:
        return None
    if isinstance(color, int) and color > 1:
        r = ((color >> 16) & 0xFF) / 255.0
        g = ((color >> 8) & 0xFF) / 255.0
        b = (color & 0xFF) / 255.0
        return (r, g, b)
    if isinstance(color, (int, float)):
        g = max(0.0, min(1.0, float(color)))
        return (g, g, g)
    seq = tuple(float(x) for x in color)
    if not seq:
        return None
    if len(seq) == 1:
        g = max(0.0, min(1.0, seq[0]))
        return (g, g, g)
    if len(seq) == 3:
        r, g, b = seq
        if max(r, g, b) > 1.0:
            r, g, b = r / 255.0, g / 255.0, b / 255.0
        return (r, g, b)
    if len(seq) == 4:
        c, m, y, k = seq
        r = (1.0 - c) * (1.0 - k)
        g = (1.0 - m) * (1.0 - k)
        b = (1.0 - y) * (1.0 - k)
        return (r, g, b)
    return None


def classify_highlight_rgb(
    rgb: Optional[Tuple[float, float, float]], *, is_background: bool = False
) -> Optional[str]:
    """Classify normalized RGB tuple into 'red', 'orange', or None."""
    if rgb is None:
        return None
    r, g, b = rgb
    if is_background:
        if r >= 0.80 and (r - max(g, b)) >= 0.08 and (g - b) < 0.12:
            return "red"
        if r >= 0.85 and g >= 0.70 and b <= 0.78 and (r - b) >= 0.15 and (g - b) >= 0.08:
            return "orange"
        return None
    if r >= 0.55 and (r - max(g, b)) >= 0.25 and g <= 0.45 and b <= 0.45:
        return "red"
    if r >= 0.70 and 0.25 <= g <= 0.70 and b <= 0.30 and (r - b) >= 0.45:
        return "orange"
    return None


RE_HEX_COLOR = re.compile(r"#([0-9a-fA-F]{6})")
RE_RGB_COLOR = re.compile(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)")


def _parse_css_color(style: str) -> Optional[str]:
    low = style.lower()
    if "color" not in low:
        return None
    m_hex = RE_HEX_COLOR.search(low)
    if m_hex:
        val = int(m_hex.group(1), 16)
        return classify_highlight_rgb(to_rgb01(val), is_background="background" in low)
    m_rgb = RE_RGB_COLOR.search(low)
    if m_rgb:
        rgb = to_rgb01([int(m_rgb.group(i)) for i in (1, 2, 3)])
        return classify_highlight_rgb(rgb, is_background="background" in low)
    if re.search(r"color\s*:\s*red\b", low):
        return "red"
    if re.search(r"color\s*:\s*orange\b", low):
        return "orange"
    return None


@dataclass
class FlaggedSpan:
    level: str  # "red" | "orange"
    text: str
    source_file: str

    def to_dict(self) -> Dict[str, str]:
        return {"level": self.level, "text": self.text, "source_file": self.source_file}


def parse_html_report(html_text: str, source_name: str = "report.html") -> List[FlaggedSpan]:
    """Extract CNKI/CQVIP red and orange flagged text spans from an HTML report."""
    soup = BeautifulSoup(html_text, "html.parser")
    spans: List[FlaggedSpan] = []

    for tag in soup.find_all(["span", "font", "p"]):
        # Avoid double-counting parent <p> when it wraps child <span> highlights.
        if tag.name == "p" and tag.find(["span", "font"]):
            continue
        classes = " ".join(tag.get("class") or []).lower()
        style = str(tag.get("style") or "")
        level: Optional[str] = None

        if any(k in classes for k in ("span-ai", "ai-high", "high", "red", "heavy", "severe")):
            level = "red"
        elif any(k in classes for k in ("span-mixed", "medium", "mid", "orange", "warn", "moderate")):
            level = "orange"
        else:
            level = _parse_css_color(style)

        if level:
            text = re.sub(r"\s+", " ", tag.get_text(" ", strip=True)).strip()
            if len(text) >= 8:
                spans.append(FlaggedSpan(level=level, text=text, source_file=source_name))

    return spans


MIN_SAFE_PDFMINER_VERSION = 20251230  # Fixes CVE-2025-64512 and follow-up CVE-2025-70559


def check_pdfminer_version(version_str: str) -> int:
    """Validate pdfminer.six version >= 20251230 (blocks CVE-2025-64512 / CVE-2025-70559)."""
    m = re.match(r"^(\d{8})", str(version_str or "").strip())
    if not m:
        raise UnsafeArchiveError(
            f"Unrecognized pdfminer.six version {version_str!r}; require >= {MIN_SAFE_PDFMINER_VERSION}."
        )
    ver_int = int(m.group(1))
    if ver_int < MIN_SAFE_PDFMINER_VERSION:
        raise UnsafeArchiveError(
            f"Unsafe pdfminer.six version {ver_int} (< {MIN_SAFE_PDFMINER_VERSION}, "
            f"vulnerable to CVE-2025-64512 / CVE-2025-70559). Upgrade with: "
            f'pip install "pdfminer.six>={MIN_SAFE_PDFMINER_VERSION}"'
        )
    return ver_int


def _rect_covers_char(
    rect_bbox: Tuple[float, float, float, float],
    char_bbox: Tuple[float, float, float, float],
    tol: float = 1.0,
) -> bool:
    rx0, ry0, rx1, ry1 = rect_bbox
    cx = (char_bbox[0] + char_bbox[2]) * 0.5
    cy = (char_bbox[1] + char_bbox[3]) * 0.5
    return (rx0 - tol) <= cx <= (rx1 + tol) and (ry0 - tol) <= cy <= (ry1 + tol)


def _join_pdf_chunks(chunks: List[str]) -> str:
    raw = "".join(chunks)
    return re.sub(r"\s+", " ", raw).strip()


def parse_pdf_report(
    pdf_path: str | Path,
    *,
    source_name: Optional[str] = None,
    min_span_chars: int = 8,
) -> List[FlaggedSpan]:
    """Extract CNKI/CQVIP red and orange flagged text spans from a PDF report.

    Uses optional lazy-imported `pdfminer.six >= 20251230` (MIT, CVE-2025-64512 &
    CVE-2025-70559 patched). Detects both:
      1. Foreground colored text (`LTChar.graphicstate.ncolor` in RGB/CMYK/Gray).
      2. Filled red/pink/orange highlight rectangles (`LTRect`/`LTCurve`) behind text.
    """
    try:
        import pdfminer  # type: ignore[import-untyped]
        from pdfminer.high_level import extract_pages  # type: ignore[import-untyped]
        from pdfminer.layout import (  # type: ignore[import-untyped]
            LTAnno,
            LTChar,
            LTCurve,
            LTRect,
            LTTextContainer,
            LTTextLine,
        )
    except ImportError as exc:
        raise RuntimeError(
            f"Optional PDF report parser requires pdfminer.six>={MIN_SAFE_PDFMINER_VERSION}. "
            f'Install with: pip install "pdfminer.six>={MIN_SAFE_PDFMINER_VERSION}"'
        ) from exc

    check_pdfminer_version(getattr(pdfminer, "__version__", ""))

    path = Path(pdf_path)
    base_name = source_name or path.name
    spans: List[FlaggedSpan] = []

    for page_num, layout in enumerate(extract_pages(str(path)), start=1):
        highlight_rects: List[Tuple[Tuple[float, float, float, float], str]] = []
        text_containers: List[object] = []

        def _collect(obj: object) -> None:
            if isinstance(obj, (LTRect, LTCurve)) and getattr(obj, "fill", False):
                lvl = classify_highlight_rgb(
                    to_rgb01(getattr(obj, "non_stroking_color", None)),
                    is_background=True,
                )
                if lvl:
                    highlight_rects.append((obj.bbox, lvl))
            if isinstance(obj, LTTextContainer):
                text_containers.append(obj)
                return
            if hasattr(obj, "__iter__"):
                for child in obj:  # type: ignore[union-attr]
                    _collect(child)

        _collect(layout)

        page_tag = f"{base_name}#p{page_num}"
        for container in text_containers:
            cur_level: Optional[str] = None
            buf: List[str] = []

            def _flush() -> None:
                nonlocal cur_level, buf
                if cur_level and buf:
                    cleaned = _join_pdf_chunks(buf)
                    if len(cleaned) >= min_span_chars:
                        spans.append(FlaggedSpan(level=cur_level, text=cleaned, source_file=page_tag))
                cur_level = None
                buf = []

            for line in container:  # type: ignore[attr-defined]
                if not isinstance(line, LTTextLine):
                    continue
                for elem in line:
                    if isinstance(elem, LTChar):
                        ch = elem.get_text()
                        ncolor = elem.graphicstate.ncolor if elem.graphicstate else None
                        lvl = classify_highlight_rgb(to_rgb01(ncolor), is_background=False)
                        if lvl is None and highlight_rects:
                            # Prefer 'red' over 'orange' if overlapping highlight boxes exist
                            for r_bbox, r_lvl in highlight_rects:
                                if _rect_covers_char(r_bbox, elem.bbox):
                                    lvl = r_lvl
                                    if lvl == "red":
                                        break
                        if lvl != cur_level:
                            _flush()
                            cur_level = lvl
                        if cur_level:
                            buf.append(ch)
                    elif isinstance(elem, LTAnno):
                        txt = elem.get_text()
                        if cur_level and txt:
                            buf.append(" " if txt == "\n" else txt)
            _flush()

    return spans


def parse_report_path(report_path: str | Path) -> Dict:
    """Safely parse a CNKI/CQVIP .html, .pdf, or .zip report archive into flagged spans."""
    path = Path(report_path)
    all_spans: List[FlaggedSpan] = []
    scanned_files: List[str] = []
    suffix = path.suffix.lower()

    if suffix == ".zip":
        with safe_extract_zip(path) as tmpdir:
            html_files = sorted(tmpdir.rglob("*.htm*"))
            for html_file in html_files:
                rel = str(html_file.relative_to(tmpdir))
                scanned_files.append(rel)
                raw = html_file.read_text(encoding="utf-8", errors="ignore")
                all_spans.extend(parse_html_report(raw, source_name=rel))
            # If ZIP contains no HTML spans (e.g., PDF-only CNKI/CQVIP export), parse embedded PDFs
            if not all_spans:
                for pdf_file in sorted(tmpdir.rglob("*.pdf")):
                    rel = str(pdf_file.relative_to(tmpdir))
                    scanned_files.append(rel)
                    all_spans.extend(parse_pdf_report(pdf_file, source_name=rel))
    elif suffix in (".html", ".htm"):
        scanned_files.append(path.name)
        raw = path.read_text(encoding="utf-8", errors="ignore")
        all_spans.extend(parse_html_report(raw, source_name=path.name))
    elif suffix == ".pdf":
        scanned_files.append(path.name)
        all_spans.extend(parse_pdf_report(path, source_name=path.name))
    else:
        raise ValueError(f"Unsupported report format (expected .zip/.html/.htm/.pdf): {path.suffix}")

    red_count = sum(1 for s in all_spans if s.level == "red")
    orange_count = sum(1 for s in all_spans if s.level == "orange")
    return {
        "report": str(path),
        "scanned_files": scanned_files,
        "red_count": red_count,
        "orange_count": orange_count,
        "spans": [s.to_dict() for s in all_spans],
    }
