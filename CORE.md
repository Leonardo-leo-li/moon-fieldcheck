# Auditing Word citation fields

The MoonBit library compares two ordered streams of Word field events. It can flag a citation that still has the same citation identifier but now refers to a different set of items. A paragraph move or a change to a locator alone leaves that set unchanged.

## Run an example

From the module root with a MoonBit toolchain installed, run the following commands.

~~~sh
moon check
moon build
moon test
moon run cmd/demo
moon test --target js
moon build --target js --release preview
~~~

The [demo](cmd/demo/main.mbt) splits the field instruction across two fragments. Both versions use the same synthetic citation ID. The cited item changes from 11 to 22. The [expected report](cmd/demo/expected.txt) records one `ITEMS_CHANGED` from paragraph 2 to paragraph 5. Neither item number appears in the report.

For a MoonBit consumer, import `"Leonardo-leo-li/moon-fieldcheck" @audit` in the package. Call `@audit.inspect_fields(before, after)` for a typed `Report` or `@audit.compare(before, after)` for serialized JSON. Both arguments are strings containing JSON arrays. The only library import is the standard MoonBit JSON package.

In Node.js the compiled CommonJS adapter exposes the same serialized API.

~~~js
const {compare} = require('./_build/js/release/build/preview/preview.js')
const data = {citationID:'sample', citationItems:[{id:12}]}
const stream = JSON.stringify([
  ['begin', 8, ''],
  ['instr', 8, ' ADDIN ZOTERO_ITEM '],
  ['instr', 8, 'CSL_CITATION ' + JSON.stringify(data)],
  ['separate', 8, ''],
  ['end', 8, '']
])
const result = JSON.parse(compare('[]', stream))
console.log(result.changes) // [{code:'ADDED', before:0, after:8}]
~~~

## Separate note streams

The original `inspect_fields` and `compare` functions still take two flat event arrays. Use `@audit.inspect_notes(before, after)` for a typed `NoteReport`, `@audit.compare_notes(before, after)` for JSON, or `compareNotes` from the CommonJS adapter. Pass two JSON strings containing arrays of event arrays. Call once for footnotes and separately for endnotes. The caller supplies normal notes in main-text anchor order, with an empty array for every anchored note that contains no fields.

```js
const {compareNotes} = require('./_build/js/release/build/preview/preview.js')
const field = [['begin', 2, ''], ['instr', 2, 'PAGE'], ['end', 2, '']]
const out = JSON.parse(compareNotes(JSON.stringify([[], field]), '[]'))
console.log(out.before_notes, out.before.other) // 2 1
```

Each note has its own field stack. A field left open at the end of a note cannot consume the next note's closing delimiter. All fields of one kind share a single index of citation IDs, allowing a citation to change note positions. Ambiguity or structural issues suppress unmatched changes for that kind alone. A note moving without an item change counts as unchanged. A move between the body and a note can surface as two independent changes.

The report adds `before_notes` and `after_notes` for the number of notes on each side. On each change, `before_note` and `after_note` identify the note, while `before` and `after` give the paragraph inside it. Missing positions are zero. On an issue, `note` and `paragraph` identify the location. Field ordinals and related ordinals count all fields within the same note kind in anchor order. Invalid event envelopes fail the entire collection and preserve no partial comparison.

## Field events

Each event contains exactly three values, in the following order.

| Position | Value | Rule |
| --- | --- | --- |
| 1 | Event type | One of `begin`, `instr`, `separate`, `end`, with exact casing |
| 2 | Paragraph | Integer JSON token from 1 through 2147483647 |
| 3 | Text | Exact instruction fragment for `instr`, empty string otherwise |

Preserve the original ordering and spaces in instruction fragments. An explicit stack keeps nested fields separate. A separator is optional. After one separator, new nested fields can still begin in the result. Another separator or instruction on that same frame raises a diagnostic. Closing events pop the innermost field. A field extending over several paragraphs uses its opening paragraph as the location.

The recognizer requires leading `ADDIN ZOTERO_ITEM` or `ADDIN ZOTERO_BIBL` tokens. It ignores command casing and surrounding whitespace. For citations it accepts an optional `CSL_CITATION` marker followed by one JSON object. Duplicate JSON keys are rejected. Bibliography fields are counted by prefix only. Their contents and all ordinary field results are outside the comparison.

After the object the recognizer accepts one optional Word formatting switch, exactly `\* MERGEFORMAT`, separated from the object by at least one space, tab, CR or LF. Its spelling and internal space are literal. Repeated switches, arbitrary suffixes, other switches and malformed JSON produce `BAD_CITATION_JSON`. The same characters inside a valid JSON string remain data.

## Interpreting reports

Check `ok` first. A false value indicates a bad event envelope on at least one side. The rejected side has zero counts. No changes are inferred from an invalid envelope. A true value can still accompany individual field problems.

The `before` and `after` summaries count `fields` by opening order, including unfinished fields. The sum of `citations`, `bibliographies` and `other` equals `fields`. The `stable` count includes only closed, structurally intact citations with a usable item set and unique citation ID on that side.

Each issue includes the document side, code, paragraph and one-based field ordinal. The `related` ordinal points to the first matching field for a duplicate ID. Zero means unavailable or inapplicable.

| Issue codes | What to inspect |
| --- | --- |
| INVALID_JSON, INVALID_EVENT | Input decoding, event arity, types, paragraph range and fragment placement |
| ORPHAN_INSTR, ORPHAN_SEPARATE, ORPHAN_END | Control or instruction outside any open field |
| DUPLICATE_SEPARATE, INSTR_AFTER_SEPARATE, UNCLOSED_FIELD | Delimiter order and unfinished fields |
| BAD_CITATION_JSON | Missing or malformed payload, duplicate JSON keys or a non-object root |
| MISSING_CITATION_ID, UNSTABLE_CITATION_ID | Missing, null or empty ID, non-string ID, whitespace, control characters or more than 512 UTF-16 code units |
| DUPLICATE_CITATION_ID | Reused case-sensitive identifier. All its occurrences are excluded |
| INVALID_CITATION_ITEMS, MISSING_ITEM_ID | Missing or empty array, wrong container type or an unusable item identifier |

The ID length and whitespace checks are local review heuristics. They do not certify compatibility with every Zotero version. The parser uses MoonBit's default JSON depth limit.

## Matching rules and limits

Each item uses the set of all nonblank strings in its `uris` array. Sorting and deduplication make `[A,B]`, `[B,A]` and `[B,A,A]` equivalent. Exact strings are preserved without URL rewriting. A change to one alias can change the set even when the underlying work is the same. Equal URI sets do not establish bibliographic identity.

If there are no usable URI strings, the comparison uses the top-level item `id` when it is a nonblank string or a sequence of unsigned decimal digits encoded as a JSON number. Integer tokens retain their original digits, including beyond 2⁵³. URI sets, text IDs and integer IDs use distinct namespaces. Changing representation can therefore change a set. A numeric library-local ID may refer to different works across libraries.

The comparison ignores item order and repetition, locators, metadata, titles and rendered citation text. It compares sorted, distinct item keys. Every exact citation ID match contributes either to `unchanged` or to one `ITEMS_CHANGED` entry.

If either side has any issue, unmatched IDs are left unresolved. For two clean streams, a one-to-one item set among the remaining unmatched IDs produces `ID_CHANGED`. Treat that label as a possible reassignment. A deletion and independent insertion could look identical. Multiple plausible candidates are not paired. Remaining unmatched fields appear as `REMOVED` or `ADDED`. Change locations are opening paragraphs, with 0 for an absent side. Several fields can share a paragraph.

The core works in memory and does no file, library or network access. It reports counts, codes and positions. Inputs still contain sensitive material, and even a report can disclose document structure. Keep raw event streams private. The result cannot establish authorship, bibliographic correctness, the cause of a difference or whether a deletion was intentional.
