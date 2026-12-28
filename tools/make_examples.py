"""Generate two synthetic, self-contained DOCX fixtures without Office."""

import argparse
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
import zipfile

sys.dont_write_bytecode = True
from docx_events import W

ET.register_namespace("w", W)
XML = "{http://www.w3.org/XML/1998/namespace}"
WORD = "{" + W + "}"
TYPES = b"""<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
RELS = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""


def _element(parent, tag, **attrs):
    return ET.SubElement(parent, WORD + tag, {WORD + k: v for k, v in attrs.items()})


def _text(paragraph, value, name="t"):
    node = _element(_element(paragraph, "r"), name)
    node.set(XML + "space", "preserve")
    node.text = value


def _citation(cid, item):
    payload = {
        "citationID": cid,
        "properties": {"formattedCitation": "[%d]" % item,
                       "plainCitation": "[%d]" % item, "noteIndex": 0},
        "citationItems": [{
            "id": 100 + item,
            "uris": ["http://zotero.org/users/local/EXAMPLE1/items/SYNTH%03d" % item],
            "itemData": {"id": 100 + item, "type": "article-journal",
                         "title": "Synthetic example %d" % item},
        }],
        "schema": "https://github.com/citation-style-language/schema/raw/master/csl-citation.json",
    }
    return " ADDIN ZOTERO_ITEM CSL_CITATION " + json.dumps(payload, separators=(",", ":")) + " "


def _field(paragraph, instruction, display, simple=False):
    if simple:
        _text(_element(paragraph, "fldSimple", instr=instruction), display)
        return
    _element(_element(paragraph, "r"), "fldChar", fldCharType="begin")
    # Split a field name and split the JSON at an arbitrary run boundary.
    for fragment in (instruction[:13], instruction[13:75], instruction[75:]):
        if fragment:
            _text(paragraph, fragment, "instrText")
    _element(_element(paragraph, "r"), "fldChar", fldCharType="separate")
    _text(paragraph, display)
    _element(_element(paragraph, "r"), "fldChar", fldCharType="end")


def xml_document(after, notes=False):
    root = ET.Element(WORD + "document")
    body = _element(root, "body")
    _text(_element(body, "p"), "Synthetic citation comparison")
    p = _element(body, "p")
    _text(p, "Unchanged ")
    _field(p, _citation("keep001", 1), "[1]")
    p = _element(body, "p")
    if after:
        _text(p, "Citation removed.")
    else:
        _text(p, "Present before editing ")
        _field(p, _citation("lost002", 2), "[2]", simple=True)
    table = _element(body, "tbl")
    _element(_element(table, "tblPr"), "tblW", w="7000", type="dxa")
    _element(_element(table, "tblGrid"), "gridCol", w="7000")
    cell = _element(_element(table, "tr"), "tc")
    _element(_element(cell, "tcPr"), "tcW", w="7000", type="dxa")
    p = _element(cell, "p")
    _text(p, "Changed item ")
    item = 4 if after else 3
    _field(p, _citation("edit003", item), "[%d]" % item)
    p = _element(body, "p")
    _field(p, ' ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY ',
           "Synthetic bibliography")
    if notes:
        for key in (["98", "57", "90"] if after else ["9", "13", "31"]):
            _element(_element(_element(body, "p"), "r"), "footnoteReference", id=key)
        if not after:
            _element(_element(_element(body, "p"), "r"), "endnoteReference", id="9")
    _element(body, "sectPr")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def note_xml(kind, after):
    """Reorder the XML definitions and renumber anchors between the two files."""
    root = ET.Element(WORD + kind + "s")
    for key, role in [("-1", "separator"), ("0", "continuationSeparator")]:
        block = _element(root, kind, id=key, type=role)
        _element(_element(_element(block, "p"), "r"), role)
    if kind == "endnote":
        entries = [("9", "endgone", 9, 1)]
    elif after:
        entries = [("90", None, 0, 1), ("57", "fnkeep", 6, 1), ("98", "fnedit", 8, 1)]
    else:
        entries = [("31", "fnkeep", 6, 1), ("13", "fnedit", 7, 2), ("9", None, 0, 1)]
    for key, cid, item, n in entries:
        block = _element(root, kind, id=key)
        p = _element(block, "p")
        _element(_element(p, "r"), kind + "Ref")
        if n == 2:
            _text(p, "Synthetic opening paragraph.")
            p = _element(block, "p")
        if cid:
            _field(p, _citation(cid, item), "[%d]" % item)
        else:
            _text(p, "Synthetic note without fields.")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def make_examples(folder, notes=False):
    dest = Path(folder)
    dest.mkdir(parents=True, exist_ok=True)
    paths = [dest / "before.docx", dest / "after.docx"]
    if any(p.exists() or p.is_symlink() for p in paths):
        raise FileExistsError()
    for after, path in enumerate(paths):
        with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
            extra = []
            if notes:
                extra = ["footnote"] if after else ["footnote", "endnote"]
            overrides = "".join(
                '<Override PartName="/word/{0}s.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{0}s+xml"/>'.format(kind)
                for kind in extra)
            archive.writestr("[Content_Types].xml", TYPES.replace(b"</Types>", overrides.encode() + b"</Types>"))
            archive.writestr("_rels/.rels", RELS)
            archive.writestr("word/document.xml", xml_document(after, notes))
            if extra:
                relationships = ET.Element("Relationships", xmlns="http://schemas.openxmlformats.org/package/2006/relationships")
                for kind in extra:
                    ET.SubElement(relationships, "Relationship", Id="rId" + kind,
                                  Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/" + kind + "s",
                                  Target=kind + "s.xml")
                    archive.writestr("word/" + kind + "s.xml", note_xml(kind, after))
                archive.writestr("word/_rels/document.xml.rels", ET.tostring(relationships, encoding="utf-8"))
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="make_examples.py", description=__doc__)
    parser.add_argument("folder")
    parser.add_argument("--notes", action="store_true", help="include synthetic footnotes and endnotes")
    args = parser.parse_args()
    try:
        make_examples(args.folder, args.notes)
    except (OSError, ValueError):
        sys.exit("Cannot create examples. Choose an empty writable directory.")
    print("Created before.docx and after.docx (synthetic).")
