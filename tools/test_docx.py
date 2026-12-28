"""All tests use synthetic XML, in-memory ZIPs and a stub Node process."""

from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import zipfile

sys.dont_write_bytecode = True
import compare
import docx_events as doc
import make_examples as examples


def xml(body, ns=doc.W):
    return ('<w:document xmlns:w="%s"><w:body>%s</w:body></w:document>'
            % (ns, body)).encode("utf-8")


def archive(content, extra=()):
    buff = io.BytesIO()
    with zipfile.ZipFile(buff, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", examples.TYPES)
        z.writestr("_rels/.rels", examples.RELS)
        z.writestr(doc.PART, content)
        for name, data in extra:
            z.writestr(name, data)
    return buff.getvalue()


def read(data):
    with patch.object(Path, "is_file", return_value=True), \
            patch.object(Path, "open", return_value=io.BytesIO(data)):
        return doc.read_events("private-synthetic-filename.docx")


class Fields(unittest.TestCase):
    def test_examples(self):
        for after in (False, True):
            events = read(archive(examples.xml_document(after)))
            self.assertEqual([p for kind, p, _ in events if kind == "begin"],
                             [2, 4, 5] if after else [2, 3, 4, 5])
            text = "".join(value for _, _, value in events)
            self.assertEqual(text.count("ADDIN ZOTERO_ITEM CSL_CITATION"), 2 if after else 3)
            self.assertIn("keep001", text)
            self.assertEqual("lost002" in text, not after)
            self.assertIn("edit003", text)
            self.assertIn("SYNTH004" if after else "SYNTH003", text)
            self.assertIn("ZOTERO_BIBL", text)
            self.assertNotIn("Synthetic bibliography", text)

    def test_simple_nested_complex_and_fragment_boundaries(self):
        body = """<w:p><w:fldSimple w:instr=" OUT ">
        <w:r><w:fldChar w:fldCharType="begin"/></w:r>
        <w:r><w:instrText> A&amp;</w:instrText></w:r>
        <w:r><w:instrText>文 </w:instrText></w:r>
        <w:r><w:fldChar w:fldCharType="separate"/></w:r>
        <w:r><w:t>PRIVATE_RESULT</w:t></w:r>
        <w:r><w:fldChar w:fldCharType="end"/></w:r>
        </w:fldSimple></w:p>"""
        self.assertEqual(read(archive(xml(body, doc.STRICT))), [
            ["begin", 1, ""], ["instr", 1, " OUT "], ["separate", 1, ""],
            ["begin", 1, ""], ["instr", 1, " A&"], ["instr", 1, "文 "],
            ["separate", 1, ""], ["end", 1, ""], ["end", 1, ""],
        ])

    def test_multiline_field_and_unbalanced_order_pass_through(self):
        body = """<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r></w:p>
        <w:p><w:r><w:instrText>FOO</w:instrText></w:r></w:p><w:p/>
        <w:p><w:r><w:fldChar w:fldCharType="end"/></w:r>
        <w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>"""
        self.assertEqual(read(archive(xml(body))), [
            ["begin", 1, ""], ["instr", 2, "FOO"], ["end", 4, ""], ["end", 4, ""],
        ])

    def test_deleted_rows_runs_text_boxes_and_other_parts(self):
        body = """<w:p>
        <w:del><w:fldSimple w:instr="DELETED"/></w:del>
        <w:moveFrom><w:fldSimple w:instr="MOVED"/></w:moveFrom>
        <w:r><w:delInstrText>DELETED</w:delInstrText></w:r>
        <w:r><w:drawing><w:txbxContent><w:p><w:fldSimple w:instr="BOX"/>
        </w:p></w:txbxContent></w:drawing></w:r></w:p>
        <w:tbl><w:tr><w:trPr><w:del/></w:trPr><w:tc><w:p>
        <w:fldSimple w:instr="ROW"/></w:p></w:tc></w:tr>
        <w:tr><w:tc><w:p><w:ins><w:fldSimple w:instr="VISIBLE"/></w:ins>
        </w:p></w:tc></w:tr></w:tbl>"""
        other = [(name, b"not even XML") for name in
                 ("word/comments.xml", "word/footer1.xml", "word/footnotes.xml")]
        self.assertEqual(read(archive(xml(body), other)), [
            ["begin", 2, ""], ["instr", 2, "VISIBLE"], ["separate", 2, ""], ["end", 2, ""],
        ])

    def test_unsupported_structures(self):
        for body in ('<w:p><w:fldSimple/></w:p>', '<w:altChunk/>',
                     '<w:p><w:r><w:fldChar w:fldCharType="unknown"/></w:r></w:p>',
                     '<mc:AlternateContent xmlns:mc="%s"/>' % doc.MC,
                     '<w:fldSimple w:instr="OUT"/>', '<w:p><w:p/></w:p>'):
            with self.subTest(body=body), self.assertRaises(doc.DocxError):
                read(archive(xml(body)))

    def test_xml_rejections(self):
        declaration = '<!DOCTYPE w:document [<!ENTITY x SYSTEM "file:///not-a-file">]>'
        for data in (b"<broken>", b"<other/>", b"<!DOCTYPE w:document>" + xml(""),
                     (declaration + xml("").decode()).encode("utf-16"),
                     xml("<w:sdt>" * 130 + "</w:sdt>" * 130)):
            with self.assertRaises(doc.DocxError):
                read(archive(data))

    def test_zip_paths_limits_and_corruption(self):
        for name in ("../evil", "word/../evil", "C:/bad", "/bad", "word/DOCUMENT.XML"):
            with self.assertRaises(doc.DocxError):
                read(archive(xml(""), [(name, b"")]))
        for data in (b"bad archive", archive(xml(""))[:-1],
                     archive(b"x" * (doc.MAX_DOCUMENT + 1))):
            with self.assertRaises(doc.DocxError):
                read(data)
        with patch.object(doc, "MAX_MEMBERS", 2), self.assertRaises(doc.DocxError):
            read(archive(xml("")))
        with patch.object(doc, "MAX_INSTRUCTIONS", 2), self.assertRaises(doc.DocxError):
            read(archive(xml('<w:p><w:fldSimple w:instr="文"/></w:p>')))

    def test_no_private_error_or_data_in_command(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(compare.main(["private-before.txt", "private-after.txt"]), 2)
        self.assertNotIn("private-", err.getvalue())
        events = [["instr", 1, "文本"]]
        with patch.object(compare, "read_events", side_effect=[events, []]), \
                patch.object(Path, "is_file", return_value=True), \
                patch.object(compare.shutil, "which", return_value="node"), \
                patch.object(compare.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], 0, b"OK")) as proc:
            self.assertEqual(compare.compare("private-a.docx", "private-b.docx"), b"OK")
            self.assertNotIn("private-", repr(proc.call_args.args[0]))
            self.assertEqual(json.loads(proc.call_args.kwargs["input"].decode("utf-8")),
                             {"before": events, "after": []})

    def test_no_overwrite(self):
        for name in ("before.docx", "output.txt"):
            with self.assertRaises(doc.DocxError):
                compare.compare("before.docx", "after.docx", name)
        with patch.object(Path, "exists", return_value=True), self.assertRaises(doc.DocxError):
            compare.compare("before.docx", "after.docx", "existing.html")


def read_notes(data):
    with patch.object(Path, "is_file", return_value=True), \
            patch.object(Path, "open", return_value=io.BytesIO(data)):
        return doc.read_sections("private-note-filename.docx")


def note_doc(body, notes=None, ns=doc.W):
    parts = []
    if notes is not None:
        content = ('<w:footnotes xmlns:w="%s">%s</w:footnotes>' % (ns, notes)).encode()
        parts.append(("word/footnotes.xml", content))
    return archive(xml(body, ns), parts)


class Notes(unittest.TestCase):
    anchor = '<w:p><w:r><w:footnoteReference w:id="7"/></w:r></w:p>'
    plain = '<w:footnote w:id="7"><w:p/></w:footnote>'
    with_field = '<w:footnote w:id="7"><w:p><w:fldSimple w:instr="PAGE"/></w:p></w:footnote>'

    def test_reference_order_table_paragraphs_and_separator_roles(self):
        notes = '''
            <w:footnote w:id="0" w:type="continuationSeparator"><w:p>
            <w:fldSimple w:instr="IGNORED"/></w:p></w:footnote>
            <w:footnote w:id="-1" w:type="separator"><w:p/></w:footnote>
            <w:footnote w:id="704" w:type="continuationNotice"><w:p/></w:footnote>
            <w:footnote w:id="55"><w:p><w:fldSimple w:instr="ORPHAN"/></w:p></w:footnote>
            <w:footnote w:id="3"><w:p/><w:tbl><w:tr><w:tc><w:p>
            <w:fldSimple w:instr="PAGE"/></w:p></w:tc></w:tr></w:tbl></w:footnote>'''
        for ns in [doc.W, doc.STRICT]:
            data = note_doc(self.anchor + self.anchor.replace('"7"', '"3"'), notes + self.plain, ns)
            result = read_notes(data)
            self.assertEqual(result["footnotes"], [[], [
                ["begin",2,""], ["instr",2,"PAGE"], ["separate",2,""], ["end",2,""]]])
            self.assertEqual(result["endnotes"], [])
            self.assertEqual(result["body"], [])

    def test_dangling_malformed_and_duplicate_notes_fail_closed(self):
        for notes in [None, '', self.plain.replace('"7"', '"8"'), self.plain + self.plain,
                      self.plain + self.plain.replace('"7"', '"007"'),
                      self.plain.replace('<w:p/>', ''),
                      self.plain.replace('w:id', 'w:type="unknown" w:id'),
                      self.plain.replace('w:id', 'w:type="separator" w:id'),
                      self.plain.replace('w:id="7"', ''), self.plain.replace('7', 'secret'),
                      self.plain.replace('<w:p/>', self.anchor), "<w:bad/>"]:
            with self.subTest(notes=notes), self.assertRaises(doc.DocxError) as ctx:
                read_notes(note_doc(self.anchor, notes))
            self.assertNotIn("secret", str(ctx.exception))

    def test_bad_anchors_and_repeated_references(self):
        for body in [self.anchor + self.anchor, self.anchor.replace('"7"', '"2147483648"'),
                     self.anchor.replace('"7"', '"７"'), self.anchor.replace('w:id="7"', ''),
                     '<w:footnoteReference w:id="7"/>']:
            with self.assertRaises(doc.DocxError):
                read_notes(note_doc(body, self.plain))
        with patch.object(doc, "MAX_NOTES", 0), self.assertRaises(doc.DocxError):
            read_notes(note_doc(self.anchor, self.plain))

    def test_skipped_anchors_do_not_activate_unused_parts(self):
        for body in ["", "<w:del>" + self.anchor + "</w:del>",
                     "<w:tbl><w:tr><w:trPr><w:del/></w:trPr><w:tc>" + self.anchor +
                     "</w:tc></w:tr></w:tbl>"]:
            data = archive(xml(body), [("word/footnotes.xml", b"unused and malformed")])
            self.assertEqual(read_notes(data)["footnotes"], [])

    def test_note_xml_must_use_word_root_and_safe_parser(self):
        for bad in [b'not XML', xml(""), b'<!DOCTYPE w:footnotes>' +
                    ('<w:footnotes xmlns:w="%s">%s</w:footnotes>' % (doc.W, self.plain)).encode(),
                    b'<footnotes xmlns="wrong"/>', b'X' * (doc.MAX_DOCUMENT + 1)]:
            data = archive(xml(self.anchor), [("word/footnotes.xml",bad)])
            self.assertEqual(read(data), [])
            with self.assertRaises(doc.DocxError):
                read_notes(data)

    def test_combined_body_and_note_limits(self):
        data = note_doc(self.anchor + '<w:p><w:fldSimple w:instr="NUM"/></w:p>', self.with_field)
        for limit, n in [("MAX_INSTRUCTIONS", 6), ("MAX_EVENTS", 7)]:
            with patch.object(doc, limit, n):
                self.assertEqual(len(read(data)), 4)
                with self.assertRaises(doc.DocxError):
                    read_notes(data)


if __name__ == "__main__":
    unittest.main()
