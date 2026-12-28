# Compare Word documents locally

Use a copy of the draft from before editing and a copy of the revised draft.
Both inputs must be readable, unencrypted `.docx` files. The reader opens
them in binary read mode and leaves the documents untouched. It does not
start Word, connect to Zotero or follow links.

## Try the synthetic documents

Run these commands from the repository root with MoonBit, Node.js and
Python 3.9 or newer on PATH. Use a maintained Python release when handling
untrusted documents. The Python adapter uses only the standard library.
On Windows, `py -3` can replace `python`.

```sh
moon build --target js --release
python tools/test_docx.py
python tools/make_examples.py examples-local
python tools/compare.py examples-local/before.docx examples-local/after.docx --html examples-local/review.html
```

The generator creates two minimal Word packages with synthetic identifiers
and display text. It refuses to replace either example. Choose a new HTML
filename for each run or omit `--html` for JSON alone. Success writes a
UTF-8 JSON report to standard output, even if an HTML report was requested.
An input or execution error exits with code 2. A successful comparison can
still report issues that require review.

| Paragraph | What the synthetic edit does | Expected report |
| --- | --- | --- |
| 2 | Keeps the citation and its item | One unchanged citation |
| 3 | Removes the simple citation field | `REMOVED` at paragraph 3 in the first file |
| 4 | Changes the item in a table cell while retaining the citation ID | `ITEMS_CHANGED` at paragraph 4 in both files |
| 5 | Keeps a bibliography field | One bibliography field on each side |

The two documents contain three and two citations respectively. The first
paragraph is a heading. A reported position of zero means that the field has
no corresponding position on that side. A missing field can result from an
intentional deletion, an unlinked field or a different ID. Check the draft
before drawing a conclusion.

## What the reader sees

The adapter reads only `word/document.xml` inside each ZIP. It accepts
Transitional and Strict WordprocessingML namespaces. It numbers body
paragraphs from one in XML order, including blank paragraphs and paragraphs
inside tables. These numbers can differ from the paragraph numbers displayed
by Word. The adapter counts paragraphs even when their only runs are deleted.

- Complex fields emit the original begin, separator and end markers. Each
  `w:instrText` element emits its own text, including spaces after XML decoding.
  The MoonBit core handles split instructions, nested fields and incomplete
  field sequences.
- A `w:fldSimple` field emits a begin marker, its instruction attribute, a
  separator, any fields nested inside its result, then an end marker.
  Ordinary display text is skipped.
- Insertions and moved-to text are included. Deleted runs, moved-from
  ranges wrapped in `w:moveFrom`, deleted instruction text and table rows
  marked as deleted in row properties are skipped. This is a structural
  reading of the XML. It does not apply Word's full revision history or
  reconstruct merged paragraphs, moved ranges marked only by bookmarks,
  tracked cell changes or the visible page layout.
- Headers, footers, comments, footnotes, endnotes, text boxes, drawings,
  embedded objects and attachments are outside the comparison. There is
  no recovery of plain-text citations. Unsupported body-level alternate
  content, external document chunks, nested paragraphs or missing or
  unknown field attributes can stop the comparison. Other foreign namespace
  subtrees are skipped. The reader does not validate all OPC relationships
  or certify that Word can open an arbitrary ZIP.

## Limits and privacy

The reader never extracts ZIP members to disk. It checks the ZIP directory
first, rejects duplicate names, unsafe paths, symbolic links, encrypted
members and multi-volume or ZIP64 directories. The main part must use
stored or deflated compression. XML parsing rejects DTDs and external
entity declarations.

| Limit per document | Maximum |
| --- | ---: |
| Archive on disk | 32 MiB |
| ZIP directory size and entries | 2 MiB and 2,048 |
| Total declared uncompressed size | 128 MiB |
| Main XML size and compression ratio | 8 MiB and 500 to 1 |
| XML depth and element count | 128 and 250,000 |
| Field events and UTF-8 instruction text | 60,000 and 2 MiB |

The adapter passes a UTF-8 JSON object with `before` and `after` arrays to
`tools/compare.cjs` over standard input. An event is
`[kind, paragraph, text]`, where only `instr` carries text. This internal
stream can contain sensitive citation metadata. Keep it local and avoid
logging it. Input file paths are not passed to Node. The Node step has a
60-second timeout. The final JSON and HTML expose counts, change codes
or labels, and positions. Review these before sharing. Keep manuscripts
and reports outside public repositories.
