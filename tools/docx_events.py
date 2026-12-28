"""Read only the main Word document part. No package files are extracted."""

import stat
import struct
import zipfile
import zlib
from pathlib import Path
from xml.parsers import expat

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
STRICT = "http://purl.oclc.org/ooxml/wordprocessingml/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
PART = "word/document.xml"
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_DOCUMENT = 8 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_MEMBERS = 2048
MAX_INSTRUCTIONS = 2 * 1024 * 1024
MAX_EVENTS = 60_000


class DocxError(ValueError):
    """Public messages contain no document text, entry names or paths."""


def _check_directory(stream):
    # Reject extreme directories before ZipFile allocates one object per entry.
    stream.seek(0, 2)
    size = stream.tell()
    if size > MAX_ARCHIVE:
        raise DocxError("Archive exceeds 32 MiB.")
    stream.seek(max(0, size - 65557))
    tail = stream.read(65557)
    pos = tail.rfind(b"PK\x05\x06")
    if pos < 0 or pos + 22 > len(tail):
        raise DocxError("Invalid DOCX archive.")
    disk, start, n_disk, n, length, offset, comment = struct.unpack_from(
        "<4H2IH", tail, pos + 4
    )
    if (disk or start or n_disk != n or n > MAX_MEMBERS or length > 2 * 1024 * 1024
            or pos + 22 + comment != len(tail)
            or offset + length + 22 + comment != size):
        raise DocxError("Unsupported or oversized ZIP directory.")
    stream.seek(offset)
    directory = stream.read(length)
    index = 0
    for _ in range(n):
        if directory[index:index + 4] != b"PK\x01\x02" or index + 46 > length:
            raise DocxError("Invalid ZIP directory.")
        index += 46 + sum(struct.unpack_from("<3H", directory, index + 28))
    if index != length:
        raise DocxError("Inconsistent ZIP entry count.")


def _main_part(z):
    total = 0
    names = set()
    for entry in z.infolist():
        name = entry.orig_filename
        key = name.casefold()
        if (key in names or name != entry.filename or "\\" in name or ":" in name
                or any(x in ("", ".", "..") for x in name.removesuffix("/").split("/"))
                or entry.flag_bits & 1 or stat.S_ISLNK(entry.external_attr >> 16)):
            raise DocxError("Unsafe or duplicate archive entry.")
        names.add(key)
        total += entry.file_size
        if total > MAX_EXPANDED:
            raise DocxError("Uncompressed package exceeds 128 MiB.")
    try:
        part = z.getinfo(PART)
    except KeyError:
        raise DocxError("Missing main Word document part.") from None
    if (part.file_size > MAX_DOCUMENT or part.file_size > 500 * max(1, part.compress_size)
            or part.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
        raise DocxError("Unsupported or oversized main document part.")
    return part


class _Body:
    """Stream XML tokens and preserve logical paragraph order, including tables."""

    def __init__(self):
        self.events = []
        self.depth = self.nodes = self.skip = self.p_count = self.paragraph = 0
        self.body = self.seen = False
        self.rows = []
        self.row_properties = 0
        self.ns = ""
        self.fragments = None
        self.remaining = MAX_INSTRUCTIONS

    def emit(self, kind, text=""):
        if len(self.events) >= MAX_EVENTS:
            raise DocxError("Too many field events.")
        if not self.paragraph:
            raise DocxError("Unsupported field outside a paragraph.")
        self.remaining -= len(text.encode("utf-8"))
        if self.remaining < 0:
            raise DocxError("Field instructions exceed 2 MiB.")
        self.events.append([kind, self.paragraph, text])

    def start(self, name, attrs):
        self.depth += 1
        self.nodes += 1
        if self.depth > 128 or self.nodes > 250_000:
            raise DocxError("XML structure exceeds safety limits.")
        if self.skip:
            return
        namespace, _, tag = name.rpartition(" ")
        if self.depth == 1:
            if namespace not in (W, STRICT) or tag != "document":
                raise DocxError("Expected a WordprocessingML document.")
            self.ns = namespace
            return
        if self.depth == 2:
            if namespace == self.ns and tag == "body":
                if self.seen:
                    raise DocxError("Duplicate Word document body.")
                self.seen = self.body = True
            else:
                self.skip = self.depth
            return
        if self.fragments is not None:
            raise DocxError("Unsupported nested instruction markup.")
        if namespace == MC and tag == "AlternateContent":
            raise DocxError("AlternateContent in body text is unsupported.")
        if namespace != self.ns:
            self.skip = self.depth
            return
        if tag == "tr":
            self.rows.append(self.depth)
        elif tag == "trPr":
            self.row_properties = self.depth
        elif tag == "del" and self.row_properties:
            if not self.rows or self.row_properties != self.rows[-1] + 1:
                raise DocxError("Unexpected deleted row markup.")
            self.skip = self.rows[-1]
        elif tag in ("del", "moveFrom", "delInstrText", "delText", "drawing", "object",
                   "pict", "txbxContent", "sectPr", "pPr", "rPr", "sdtPr", "tblPr",
                   "tcPr", "tblPrEx", "trPrChange"):
            self.skip = self.depth
        elif tag in ("altChunk", "subDoc", "body", "document"):
            raise DocxError("Unsupported embedded or nested document.")
        elif tag == "p":
            if self.paragraph:
                raise DocxError("Unsupported nested paragraph.")
            self.p_count += 1
            self.paragraph = self.p_count
        elif tag == "fldChar":
            kind = attrs.get(self.ns + " fldCharType")
            if kind not in ("begin", "separate", "end"):
                raise DocxError("Unrecognized field delimiter.")
            self.emit(kind)
        elif tag == "instrText":
            self.fragments = []
        elif tag == "fldSimple":
            instr = attrs.get(self.ns + " instr")
            if instr is None:
                raise DocxError("Missing simple field instruction.")
            self.emit("begin")
            self.emit("instr", instr)
            self.emit("separate")

    def characters(self, text):
        if self.fragments is not None:
            self.fragments.append(text)

    def end(self, name):
        if self.row_properties == self.depth:
            self.row_properties = 0
        if self.rows and self.rows[-1] == self.depth:
            self.rows.pop()
        if self.skip:
            if self.skip == self.depth:
                self.skip = 0
        elif self.body:
            tag = name.rpartition(" ")[2]
            if tag == "instrText":
                self.emit("instr", "".join(self.fragments))
                self.fragments = None
            elif tag == "fldSimple":
                self.emit("end")
            elif tag == "p":
                self.paragraph = 0
            elif tag == "body":
                self.body = False
        self.depth -= 1


def _reject_declarations(*unused):
    raise DocxError("DTD and entity declarations are forbidden.")


def _parse(stream):
    state = _Body()
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartElementHandler = state.start
    parser.EndElementHandler = state.end
    parser.CharacterDataHandler = state.characters
    parser.StartDoctypeDeclHandler = _reject_declarations
    parser.EntityDeclHandler = _reject_declarations
    parser.ExternalEntityRefHandler = _reject_declarations
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    data = stream.read(MAX_DOCUMENT + 1)
    if len(data) > MAX_DOCUMENT:
        raise DocxError("Main document exceeds 8 MiB.")
    parser.Parse(data, True)
    if not state.seen:
        raise DocxError("Missing Word document body.")
    return state.events


def read_events(path):
    """Return [kind, paragraph, text] events. Malformed field order reaches the core."""
    try:
        path = Path(path)
        if path.suffix.lower() != ".docx" or not path.is_file():
            raise DocxError("Expected a readable .docx file.")
        with path.open("rb") as stream:
            _check_directory(stream)
            with zipfile.ZipFile(stream) as z:
                with z.open(_main_part(z)) as main:
                    return _parse(main)
    except DocxError:
        raise
    except (OSError, EOFError, LookupError, ValueError, RuntimeError, struct.error,
            expat.ExpatError, zlib.error, zipfile.BadZipFile, zipfile.LargeZipFile):
        raise DocxError("Cannot read DOCX archive or Word XML.") from None
