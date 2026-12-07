"""IMAGE-D4R7 - PDF and document metadata extraction.

Supports PDF, OOXML (docx/xlsx/pptx + macro variants), OpenDocument
(odt/ods/odp) and legacy OLE2 (doc/xls/ppt). The format is detected from the
file content, not the extension. These files are untrusted input, so all XML is
parsed with defusedxml, ZIP members are size-capped, and every value is
stripped of control characters before it can reach the terminal.

Requires: pypdf, olefile, defusedxml (+ cryptography for AES-encrypted PDFs)
"""
import logging
import re
import zipfile

import defusedxml.ElementTree as ET
import olefile
from defusedxml.common import DefusedXmlException
from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # keep pypdf warnings off the menu

MAX_MEMBER = 20 * 1024 * 1024  # largest ZIP member we will decompress
MAX_LIST = 20                  # cap for listed links / paths / names
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_PDF_DATE = re.compile(
    r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?([Zz]|[+-]\d{2}'?(?:\d{2}'?)?)?")


class MetadataError(Exception):
    """Raised when a file cannot be parsed as a supported document."""


def clean(value):
    """Return str(value) with control characters replaced (terminal-injection safe)."""
    return _CTRL.sub(" ", str(value)).strip()


def _header(path):
    with open(path, "rb") as fh:
        return fh.read(1024)


def is_document(path):
    """True if the file looks like a PDF, ZIP-based (Office/ODF) or OLE2 file."""
    head = _header(path)
    return (b"%PDF-" in head or head.startswith(b"PK\x03\x04")
            or head.startswith(b"\xd0\xcf\x11\xe0"))


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _local(tag):
    """Strip the XML namespace from a tag or attribute name."""
    return tag.rsplit("}", 1)[-1]


def _flatten(root, attrs=True):
    """Map child element names to their text (and optionally attributes)."""
    out = {}
    for el in root:
        name, text = _local(el.tag), clean(el.text or "")
        if name == "user-defined":  # ODF custom property
            key = next((v for k, v in el.attrib.items() if _local(k) == "name"), "")
            out[f"custom.{clean(key)}"] = text
            continue
        if text and name not in out:
            out[name] = text
        if attrs:
            for k, v in el.attrib.items():
                out.setdefault(f"{name}.{_local(k)}", clean(v))
    return out


def _zip_read(z, name):
    """Read a ZIP member if present and under MAX_MEMBER, else None."""
    try:
        if z.getinfo(name).file_size > MAX_MEMBER:
            return None
        return z.read(name)
    except KeyError:
        return None


def _xml(z, name):
    data = _zip_read(z, name)
    return ET.fromstring(data, forbid_dtd=True) if data else None


def _count(path, marker, chunk=1 << 20):
    """Count marker occurrences in a file without loading it whole."""
    n, tail = 0, b""
    with open(path, "rb") as fh:
        while block := fh.read(chunk):
            buf = tail + block
            n += buf.count(marker)
            tail = buf[-(len(marker) - 1):]
    return n


def _pdf_date(s):
    """Turn a PDF date string (D:YYYYMMDDHHmmSS+HH'mm') into readable text."""
    m = _PDF_DATE.match(s)
    if not m:
        return s
    y, mo, d, h, mi, se, tz = m.groups()
    out = f"{y}-{mo or '01'}-{d or '01'} {h or '00'}:{mi or '00'}:{se or '00'}"
    if tz:
        out += " UTC" if tz in ("Z", "z") else " " + tz.replace("'", ":").rstrip(":")
    return out


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------
def _xmp(data):
    """Flatten an XMP packet into {property: 'value, value'}."""
    try:
        root = ET.fromstring(data, forbid_dtd=True)
    except (ET.ParseError, ValueError):
        return {"error": "XMP packet could not be parsed"}
    parent = {c: p for p in root.iter() for c in p}
    found = {}
    for el in root.iter():
        if _local(el.tag) == "Description":  # properties written as attributes
            for k, v in el.attrib.items():
                if _local(k) != "about" and v.strip():
                    found.setdefault(_local(k), []).append(clean(v))
        elif len(el) == 0 and (el.text or "").strip():
            owner = el
            while _local(owner.tag) in ("li", "Seq", "Bag", "Alt") and owner in parent:
                owner = parent[owner]
            found.setdefault(_local(owner.tag), []).append(clean(el.text))
    return {k: ", ".join(dict.fromkeys(v)) for k, v in found.items()}


def _pdf_links(reader):
    """Unique hyperlink targets from the first 200 pages."""
    urls = {}
    for page in reader.pages[:200]:
        for annot in page.get("/Annots") or []:
            action = annot.get_object().get("/A")
            uri = action.get_object().get("/URI") if action else None
            if uri:
                urls.setdefault(clean(uri), None)
            if len(urls) >= MAX_LIST:
                return list(urls)
    return list(urls)


def _pdf(path):
    reader = PdfReader(path)
    sections, flags = {}, []
    if reader.is_encrypted:
        if not reader.decrypt(""):
            flags.append("Encrypted - password required, content metadata unreadable")
            return "PDF", {"Structure": {"Encrypted": "yes"}}, flags
        flags.append("Encrypted (opened with empty user password)")

    sections["Document info"] = {
        k.lstrip("/"): _pdf_date(clean(v)) if k in ("/CreationDate", "/ModDate") else clean(v)
        for k, v in (reader.metadata or {}).items()}

    root = reader.trailer["/Root"]
    xmp_ref = root.get("/Metadata")
    if xmp_ref is not None:
        sections["XMP metadata"] = _xmp(xmp_ref.get_object().get_data())

    struct = {"PDF version": clean(reader.pdf_header.lstrip("%")),
              "Pages": len(reader.pages),
              "Revisions (%%EOF count)": _count(path, b"%%EOF")}
    if "/ID" in reader.trailer:
        try:
            struct["Document ID"] = " / ".join(
                bytes(i.get_object()).hex() for i in reader.trailer["/ID"])
        except (TypeError, ValueError):
            pass
    sections["Structure"] = struct
    if struct["Revisions (%%EOF count)"] > 1:
        flags.append("Incrementally updated - earlier versions may be recoverable")

    if "/OpenAction" in root or "/AA" in root:
        flags.append("Has an open/additional action (runs when opened)")
    names = root.get("/Names")
    if names is not None and "/JavaScript" in names.get_object():
        flags.append("Contains document-level JavaScript")
    try:
        files = list(reader.attachments)
        if files:
            flags.append("Embedded files: " + ", ".join(clean(f) for f in files[:MAX_LIST]))
        fields = reader.get_fields()
        if fields:
            flags.append(f"Interactive form with {len(fields)} fields")
    except Exception:  # noqa: BLE001 - optional extras, never fatal
        pass

    links = _pdf_links(reader)
    if links:
        sections[f"Hyperlinks (first {MAX_LIST})"] = {str(i + 1): u for i, u in enumerate(links)}
    return "PDF", sections, flags


# --------------------------------------------------------------------------
# Office / OpenDocument (ZIP based)
# --------------------------------------------------------------------------
def _office(z, names, fmt):
    sections, flags = {}, []
    core = _xml(z, "docProps/core.xml")
    if core is not None:
        sections["Core properties"] = _flatten(core, attrs=False)
    app = _xml(z, "docProps/app.xml")
    if app is not None:
        props = _flatten(app, attrs=False)
        titles = [clean(e.text) for e in app.iter() if _local(e.tag) == "lpstr" and e.text]
        if titles:
            props["TitlesOfParts"] = ", ".join(titles[:MAX_LIST * 2])
        sections["Application properties"] = props
    custom = _xml(z, "docProps/custom.xml")
    if custom is not None:
        sections["Custom properties"] = {
            clean(p.get("name", "?")): clean(p[0].text or "") if len(p) else ""
            for p in custom}

    lower = [n.lower() for n in names]
    if any(n.endswith("vbaproject.bin") for n in lower):
        flags.append("Contains VBA macros")
    if any(re.search(r"(^|/)comments?\d*\.xml$", n) for n in lower):
        flags.append("Contains comments")
    doc = _zip_read(z, "word/document.xml")
    if doc:
        ins, dele = len(re.findall(rb"<w:ins\b", doc)), len(re.findall(rb"<w:del\b", doc))
        if ins or dele:
            flags.append(f"Tracked changes: {ins} insertions, {dele} deletions")
    embedded = [n for n in names if "/embeddings/" in n.lower()]
    if embedded:
        flags.append("Embedded objects: " + ", ".join(embedded[:MAX_LIST]))

    external = {}
    for n in [n for n in names if n.endswith(".rels")][:500]:
        rels = _xml(z, n)
        for rel in rels if rels is not None else []:
            if rel.get("TargetMode") == "External":
                external.setdefault(clean(rel.get("Target", "")), None)
    if external:
        flags.append(f"External references ({len(external)}): "
                     + ", ".join(list(external)[:MAX_LIST]))

    book = _xml(z, "xl/workbook.xml")
    struct = {"Package parts": len(names),
              "Media files": sum("/media/" in n for n in lower)}
    if book is not None:
        sheets = [(clean(e.get("name", "?")), e.get("state", "visible"))
                  for e in book.iter() if _local(e.tag) == "sheet"]
        struct["Sheets"] = ", ".join(n for n, _ in sheets)
        hidden = [n for n, s in sheets if s != "visible"]
        if hidden:
            flags.append("Hidden sheets: " + ", ".join(hidden))
    sections["Structure"] = struct
    return fmt, sections, flags


def _odf(z, names):
    sections, flags = {}, []
    root = _xml(z, "meta.xml")
    meta = next((e for e in root if _local(e.tag) == "meta"), root)
    sections["Document properties"] = _flatten(meta)
    if any(n.startswith(("Basic/", "Scripts/")) for n in names):
        flags.append("Contains macros/scripts")
    content = _zip_read(z, "content.xml")
    if content:
        n = len(re.findall(rb"<text:changed-region\b", content))
        if n:
            flags.append(f"Tracked changes: {n} regions")
    mime = _zip_read(z, "mimetype")
    sections["Structure"] = {"Package parts": len(names),
                             "MIME type": clean(mime.decode("utf-8", "replace")) if mime else "?"}
    return "OpenDocument", sections, flags


def _zip_doc(z):
    names = z.namelist()
    if "word/document.xml" in names:
        return _office(z, names, "Word document (OOXML)")
    if "xl/workbook.xml" in names:
        return _office(z, names, "Excel workbook (OOXML)")
    if "ppt/presentation.xml" in names:
        return _office(z, names, "PowerPoint presentation (OOXML)")
    if "meta.xml" in names and "content.xml" in names:
        return _odf(z, names)
    raise MetadataError("ZIP archive is not an Office or OpenDocument file")


# --------------------------------------------------------------------------
# Legacy OLE2 (.doc / .xls / .ppt)
# --------------------------------------------------------------------------
def _ole(path):
    props, flags = {}, []
    with olefile.OleFileIO(path) as ole:
        meta = ole.get_metadata()
        for attr in meta.SUMMARY_ATTRIBS + meta.DOCSUM_ATTRIBS:
            value = getattr(meta, attr, None)
            if attr == "thumbnail" or value in (None, b"", ""):
                continue
            if isinstance(value, bytes):
                value = value.decode("utf-8", "replace")[:200]
            props[attr] = clean(value)
        streams = ["/".join(e).lower() for e in ole.listdir()]
    if any("vba" in s or s.startswith("macros") for s in streams):
        flags.append("Contains VBA macros")
    return ("Legacy Office (OLE2)",
            {"Document properties": props, "Structure": {"OLE streams": len(streams)}}, flags)


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------
def get_doc_metadata(path):
    """Return {'format', 'sections': {title: {key: value}}, 'flags': [str]}.

    Raises MetadataError if the file is unsupported or malformed.
    """
    try:
        head = _header(path)
        if b"%PDF-" in head:
            fmt, sections, flags = _pdf(path)
        elif head.startswith(b"PK\x03\x04"):
            with zipfile.ZipFile(path) as z:
                fmt, sections, flags = _zip_doc(z)
        elif head.startswith(b"\xd0\xcf\x11\xe0"):
            fmt, sections, flags = _ole(path)
        else:
            raise MetadataError("Not a PDF, Office or OpenDocument file")
    except MetadataError:
        raise
    except DefusedXmlException as exc:
        raise MetadataError("Blocked unsafe XML (DTD/entity expansion) - possible XML bomb") from exc
    except Exception as exc:  # noqa: BLE001 - parsers raise many types on malformed input
        raise MetadataError(f"{type(exc).__name__}: {exc}") from exc
    return {"format": fmt, "sections": sections, "flags": flags}


