"""Clean-room non-destructive OOXML Word comment (<w:comment>) injector & reader (R09).

Clean-room synthesis of permissive MIT / Apache-2.0 open-source engineering patterns:
- Lossless .docx ZIP/XML round-trip where untouched parts pass through byte-for-byte
  inspired by jwmurray/docxml (MIT/Apache-2.0) and JSv4/Docxodus (MIT).
- Atomic same-directory temp-file rename + Microsoft Word '~$' owner lock-file guard
  (DocumentOpenError) inspired by pablospe/docx-editor (MIT).
- ECMA-376 compliant word/comments.xml + [Content_Types].xml + document.xml.rels
  wiring compatible with both python-docx 1.1.x and 1.2.x (zero new pip deps).

Non-negotiable engineering guardrail:
- Comment anchors (<w:commentRangeStart>/<w:commentRangeEnd>/<w:commentReference>)
  are attached ONLY around the paragraph boundary without modifying or re-creating
  any <m:oMath>, <m:oMathPara>, <w:fldChar>, <w:instrText>, or existing <w:r> nodes.
- Post-save `verify_xml_invariance(src, out)` asserts 100% SHA-256 invariance of
  every equation, field code, drawing, footnote, and physical sub/superscript.
"""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Mapping, Sequence, Union
import zipfile

from lxml import etree

from .ooxml_guard import W_NS, verify_xml_invariance

CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_NS = "http://www.w3.org/XML/1998/namespace"

COMMENTS_REL_TYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
)
COMMENTS_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
)


class DocumentOpenError(RuntimeError):
    """Raised when Microsoft Word's '~$' lock file indicates the .docx is open."""


def check_word_lock_file(docx_path: str | Path, *, force: bool = False) -> None:
    """Guard against racing Microsoft Word on an open .docx file."""
    if force:
        return
    p = Path(docx_path)
    lock_candidate = p.parent / f"~${p.name}"
    if lock_candidate.exists():
        raise DocumentOpenError(
            f"Word lock file detected ({lock_candidate.name}). "
            "Close the document in Microsoft Word/WPS or pass force=True."
        )


def _utc_iso_now() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch and epoch.isdigit():
        dt = datetime.fromtimestamp(int(epoch), tz=timezone.utc)
    else:
        dt = datetime.now(tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_content_type(ct_bytes: bytes) -> bytes:
    root = etree.fromstring(ct_bytes)
    for override in root.findall(f"{{{CT_NS}}}Override"):
        if override.get("PartName") == "/word/comments.xml":
            return ct_bytes
    el = etree.SubElement(root, f"{{{CT_NS}}}Override")
    el.set("PartName", "/word/comments.xml")
    el.set("ContentType", COMMENTS_CONTENT_TYPE)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _ensure_comments_rel(rels_bytes: bytes) -> bytes:
    root = etree.fromstring(rels_bytes)
    existing_ids = set()
    for rel in root.findall(f"{{{REL_NS}}}Relationship"):
        existing_ids.add(rel.get("Id", ""))
        if rel.get("Type") == COMMENTS_REL_TYPE:
            return rels_bytes
    n = 1
    while f"rId{n}" in existing_ids:
        n += 1
    el = etree.SubElement(root, f"{{{REL_NS}}}Relationship")
    el.set("Id", f"rId{n}")
    el.set("Type", COMMENTS_REL_TYPE)
    el.set("Target", "comments.xml")
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _build_comment_element(
    comment_id: int,
    text: str,
    *,
    author: str,
    initials: str,
    date_iso: str,
) -> etree._Element:
    c_el = etree.Element(f"{{{W_NS}}}comment")
    c_el.set(f"{{{W_NS}}}id", str(comment_id))
    c_el.set(f"{{{W_NS}}}author", author)
    c_el.set(f"{{{W_NS}}}date", date_iso)
    c_el.set(f"{{{W_NS}}}initials", initials)

    lines = text.splitlines() or [""]
    for line in lines:
        p_el = etree.SubElement(c_el, f"{{{W_NS}}}p")
        r_el = etree.SubElement(p_el, f"{{{W_NS}}}r")
        t_el = etree.SubElement(r_el, f"{{{W_NS}}}t")
        t_el.set(f"{{{XML_NS}}}space", "preserve")
        t_el.text = line
    return c_el


def _anchor_comment_on_paragraph(p_el: etree._Element, comment_id: int) -> None:
    """Wrap paragraph content with commentRangeStart/End without modifying existing children."""
    start_el = etree.Element(f"{{{W_NS}}}commentRangeStart")
    start_el.set(f"{{{W_NS}}}id", str(comment_id))

    insert_pos = 0
    if len(p_el) > 0 and p_el[0].tag == f"{{{W_NS}}}pPr":
        insert_pos = 1
    p_el.insert(insert_pos, start_el)

    end_el = etree.SubElement(p_el, f"{{{W_NS}}}commentRangeEnd")
    end_el.set(f"{{{W_NS}}}id", str(comment_id))

    ref_run = etree.SubElement(p_el, f"{{{W_NS}}}r")
    ref_el = etree.SubElement(ref_run, f"{{{W_NS}}}commentReference")
    ref_el.set(f"{{{W_NS}}}id", str(comment_id))


def read_docx_comments(docx_path: str | Path) -> List[Dict[str, Any]]:
    """Read all native Word <w:comment> entries from a .docx file."""
    with zipfile.ZipFile(str(docx_path), "r") as zf:
        if "word/comments.xml" not in zf.namelist():
            return []
        root = etree.fromstring(zf.read("word/comments.xml"))
    results: List[Dict[str, Any]] = []
    for c_el in root.findall(f"{{{W_NS}}}comment"):
        lines: List[str] = []
        for p_el in c_el.findall(f"{{{W_NS}}}p"):
            txt = "".join(t.text or "" for t in p_el.findall(f".//{{{W_NS}}}t"))
            lines.append(txt)
        results.append(
            {
                "id": int(c_el.get(f"{{{W_NS}}}id", "0")),
                "author": c_el.get(f"{{{W_NS}}}author", ""),
                "initials": c_el.get(f"{{{W_NS}}}initials", ""),
                "date": c_el.get(f"{{{W_NS}}}date", ""),
                "text": "\n".join(lines),
            }
        )
    return results


def attach_docx_comments(
    src_docx: str | Path,
    out_docx: str | Path,
    comments_by_para: Mapping[int, Union[str, Sequence[str]]],
    *,
    author: str = "eng_deai_guard",
    initials: str = "EDG",
    force: bool = False,
) -> Dict[str, Any]:
    """Attach native Word <w:comment> annotations to target paragraphs with zero XML damage."""
    src_path = Path(src_docx)
    out_path = Path(out_docx)
    check_word_lock_file(src_path, force=force)
    check_word_lock_file(out_path, force=force)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    date_iso = _utc_iso_now()
    attached: List[Dict[str, Any]] = []
    skipped_out_of_range: List[int] = []

    with zipfile.ZipFile(str(src_path), "r") as zin:
        names = zin.namelist()
        doc_root = etree.fromstring(zin.read("word/document.xml"))
        body = doc_root.find(f"{{{W_NS}}}body")
        if body is None:
            raise ValueError("Invalid .docx: missing <w:body> in word/document.xml.")
        body_paras = body.findall(f"{{{W_NS}}}p")

        if "word/comments.xml" in names:
            comments_root = etree.fromstring(zin.read("word/comments.xml"))
            existing_ids = [
                int(c.get(f"{{{W_NS}}}id", "0"))
                for c in comments_root.findall(f"{{{W_NS}}}comment")
            ]
            next_id = (max(existing_ids) + 1) if existing_ids else 1
            preserved_existing_count = len(existing_ids)
        else:
            comments_root = etree.Element(f"{{{W_NS}}}comments", nsmap={"w": W_NS})
            next_id = 1
            preserved_existing_count = 0

        for p_idx in sorted(comments_by_para.keys()):
            if p_idx < 0 or p_idx >= len(body_paras):
                skipped_out_of_range.append(p_idx)
                continue
            raw_val = comments_by_para[p_idx]
            texts = [raw_val] if isinstance(raw_val, str) else list(raw_val)
            for txt in texts:
                clean_txt = str(txt).strip()
                if not clean_txt:
                    continue
                cid = next_id
                next_id += 1
                comments_root.append(
                    _build_comment_element(
                        cid, clean_txt, author=author, initials=initials, date_iso=date_iso
                    )
                )
                _anchor_comment_on_paragraph(body_paras[p_idx], cid)
                attached.append(
                    {
                        "comment_id": cid,
                        "paragraph_index": p_idx,
                        "preview": clean_txt[:80],
                    }
                )

        new_doc_bytes = etree.tostring(
            doc_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
        new_comments_bytes = etree.tostring(
            comments_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
        new_ct_bytes = _ensure_content_type(zin.read("[Content_Types].xml"))
        rels_name = "word/_rels/document.xml.rels"
        new_rels_bytes = _ensure_comments_rel(zin.read(rels_name))

        # Atomic write to temp file in destination directory, verify invariance, then promote.
        fd, tmp_name = tempfile.mkstemp(prefix=".eng_deai_", suffix=".docx", dir=str(out_path.parent))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with zipfile.ZipFile(str(tmp_path), "w", compression=zipfile.ZIP_DEFLATED) as zout:
                for info in zin.infolist():
                    fname = info.filename
                    if fname == "word/document.xml":
                        zout.writestr(info, new_doc_bytes)
                    elif fname == "word/comments.xml":
                        zout.writestr(info, new_comments_bytes)
                    elif fname == "[Content_Types].xml":
                        zout.writestr(info, new_ct_bytes)
                    elif fname == rels_name:
                        zout.writestr(info, new_rels_bytes)
                    else:
                        zout.writestr(info, zin.read(fname))
                if "word/comments.xml" not in names:
                    zout.writestr("word/comments.xml", new_comments_bytes)

            inv_ok, diffs = verify_xml_invariance(src_path, tmp_path)
            if not inv_ok:
                raise RuntimeError(
                    f"Post-comment XML invariance check failed: {diffs}"
                )
            os.replace(str(tmp_path), str(out_path))
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise

    return {
        "src": str(src_path),
        "out": str(out_path),
        "attached_count": len(attached),
        "preserved_existing_comments": preserved_existing_count,
        "skipped_out_of_range": skipped_out_of_range,
        "xml_invariance_verified": True,
        "attached": attached,
    }
