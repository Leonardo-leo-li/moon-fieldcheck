# MoonFieldCheck 0.2.1 verification

## Interactive comparison

With MoonBit, Python 3.9+ and Node.js 20+, run from a source checkout.

```sh
moon check
moon build --target js --release preview
python3 -B tools/build_site.py
node tools/site/check.cjs
python3 -B tools/compare.py _build/pages/before.docx _build/pages/05_swap.docx --notes
```

Open [the live comparison](https://leonardo-leo-li.github.io/moon-fieldcheck/)
or `_build/pages/index.html`. Select **正文、脚注和尾注**. Both drafts still
display `[7]` but the cited item in footnote 2, paragraph 2 changes.
Remove `--notes` to reproduce the body-only report.

| Synthetic revision | Expected result with notes |
|---|---|
| 05_swap | One item replacement despite the same visible number |
| same_uri | No change when the numeric ID changes but the item URI stays the same |
| new_id | One possible change of citation ID |
| cross | Missing in a footnote and added in an endnote |
| duplicate | One body removal and one duplicate-ID warning in footnotes |
| standard | Two body changes, one footnote change and one endnote removal |

[The builder](tools/build_site.py) uses the local DOCX reader and only
generated fixtures. [The check](tools/site/check.cjs) runs the embedded
MoonBit engine, compares all 12 JSON reports with the CLI, and checks the
locations, counts and absence of raw sample identifiers in the reports.
The downloadable documents intentionally include synthetic identifiers.
This exercise covers field comparison. It does not test editing with the Zotero plug-in.

## Core and adapter checks

[Changes since 0.1.0](https://github.com/Leonardo-leo-li/moon-fieldcheck/compare/3f5c84e1792b1d8452d21edb16a1fdc3325d69a7...main) · [MIT](LICENSE)

Run these commands from the repository root. Use the MoonBit toolchain and Node.js 20 or later, plus Python 3.9 or later. No external test datasets are needed.

```sh
moon check
moon build
moon test
moon test --target js
moon run cmd/notes
moon run --target js cmd/notes
moon build --target js --release preview
node tools/check-note-revisions.cjs
```

## What changes

A manuscript can retain exactly the same number of references when a cited work changes. The default body-only reader cannot describe changes inside a note. With `--notes`, the [synthetic Word example](README.md#check-footnotes-and-endnotes) still has two body findings and adds a changed item in a moved footnote and a missing endnote citation. A note is located by its anchor order in that revision. Each note has its own field stack.

The [MoonBit example](cmd/notes/main.mbt) moves one citation between notes without changing the cited item, then changes the item as a separate control. Matching by index would confuse the move with removal.

## Independent check

[check-note-revisions.cjs](tools/check-note-revisions.cjs) constructs four known edit histories. Reverse 512 notes, prepend an empty note, change paragraph numbers and replace every fourth cited item. The expected list is computed from the edits, without parsing the generated fields. The export must return exactly 128 old/new location pairs, leave 384 citations unchanged and omit embedded synthetic markers. One split-field negative control puts the start and end in separate notes and rejects matching across that boundary.

This is a deterministic model, not a test of Word or Zotero clients. Use copies of documents locally and do not post private files. Moving between body, footnotes and endnotes crosses independently audited sections. See [supported structures](DOCX.md).

## Same count, same label, different work

Run `python3 -B tools/test_roundtrip.py`. In the original fixture, footnote 2
paragraph 2 displays `[7]`. The test changes the item identity in the hidden
instruction while preserving the citation ID and every visible footnote
text run. Both files still contain six citations across the three sections.
Counting fields or comparing visible labels alone misses this edit.
The reader must locate exactly one `ITEMS_CHANGED` there. It cannot decide
whether the substitution was intentional or whether the source is correct.

## Word save and reopen check

In a local automated check with Microsoft Word 16.0, both synthetic DOCX
files generated with `--notes` were opened read-only and saved under fresh
names in Word's default DOCX format. The full comparison JSON was identical
before and after the round trip, including the note locations. Comparing each
input with its own saved copy retained 3/2/1 citations (body/footnotes/endnotes)
for the original and 2/2/0 for the revision, with no changes or issues.
This checks the Word file conversion, not a live Zotero refresh. No personal
library, manuscript or add-in commands were used.

To repeat this separately from CI, generate the pair as described in the
[README](README.md#check-footnotes-and-endnotes). In Word, save each under a
new name as a Word document (.docx), leaving the source files intact. Compare
the two originals, then the two saved copies, using `tools/compare.py` with
`--notes`. Check all three sections, not only the top-level body. Also compare
each original against its own saved copy. Record any differences with the
Word version, save format and affected section.

**Report label.** The HTML tool in the published 0.2.0 archive displays
0.1.0 in its header. Only the display label is affected. The 0.2.1
renderer reads the version from `moon.mod`. Regenerate the report with
this package to update its header. Existing reports are unchanged.

## Related work

[mooncite 0.1.2](https://mooncakes.io/docs/yujieMamba/mooncite@0.1.2) ([source](https://github.com/yujieMamba/mooncite), Apache-2.0) renders citations. [office-lib 0.8.3](https://mooncakes.io/docs/moonbitlang/office-lib@0.8.3) ([source](https://github.com/moonbitlang/office.mbt), Apache-2.0) provides general document tooling. This library audits changes to active fields across revisions. The [Zotero integration source](https://github.com/zotero/zotero/blob/main/chrome/content/zotero/xpcom/integration.js) was consulted for the field convention ([license](https://github.com/zotero/zotero/blob/main/COPYING), AGPLv3). No source code from these three projects is bundled or linked.

The examples are synthetic. Codex assisted with design, implementation, tests, documentation and verification. The registry comparisons concern documented scope, not a performance ranking or a claim of unique functionality.
