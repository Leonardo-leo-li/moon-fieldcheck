# MoonFieldCheck 0.2.0 verification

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

## Related work

[mooncite 0.1.2](https://mooncakes.io/docs/yujieMamba/mooncite@0.1.2) ([source](https://github.com/yujieMamba/mooncite), Apache-2.0) renders citations. [office-lib 0.8.3](https://mooncakes.io/docs/moonbitlang/office-lib@0.8.3) ([source](https://github.com/moonbitlang/office.mbt), Apache-2.0) provides general document tooling. This library audits changes to active fields across revisions. The [Zotero integration source](https://github.com/zotero/zotero/blob/main/chrome/content/zotero/xpcom/integration.js) was consulted for the field convention ([license](https://github.com/zotero/zotero/blob/main/COPYING), AGPLv3). No source code from these three projects is bundled or linked.

The examples are synthetic. Codex assisted with design, implementation, tests, documentation and verification. The registry comparisons concern documented scope, not a performance ranking or a claim of unique functionality.
