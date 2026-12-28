# MoonFieldCheck

Compare two Word drafts locally for missing or changed Zotero citation fields. MoonBit reconstructs nested field instructions, identifies comparable citations and reports structural issues. The report includes locations and counts, without manuscript text or source IDs. A missing field may have been deliberately removed.

## Run the synthetic example

From the source root with the [MoonBit toolchain](https://www.moonbitlang.com/download/), Node.js 20+ and Python 3.9+ on PATH, run the following. No third-party Python or npm packages are required. Use a maintained Python release for untrusted documents. Use `py -3` on Windows in place of `python3`.

```sh
moon check
moon build
moon test
moon test --target js
moon run cmd/demo
moon build --target js --release preview
python3 -B tools/test_docx.py
python3 -B tools/test_roundtrip.py
python3 -B tools/make_examples.py _build/example
python3 -B tools/compare.py _build/example/before.docx _build/example/after.docx --html _build/example/review.html
```

Open the new HTML file. Paragraph 3 is missing a citation and paragraph 4 references a different item. Paragraph 2 retained the same citation. Choose fresh output names on a second run. To select two document copies using a local file chooser, run `python3 -B tools/pick.py` with Tk installed. No Word or Zotero installation is needed to run these tests.

## How to use the result

The [MoonBit API and event schema](CORE.md) work without the Word adapter. [The adapter](DOCX.md) reads only the main DOCX part and feeds field events to the compiled core via stdin. It includes table paragraphs, skips tracked deletions and does not cover footnotes, headers or bibliography contents. It rejects unsupported structures. A plain-text reference no longer carries an active field. Missing or ambiguous IDs limit what can be established. Check both originals before attributing a change. Do not share real documents, intermediate events or private reports in public issues.

## 中文速查

生成的 HTML 按正文段落定位问题。表格内的段落也计数。先看异常提示，再对照两份原文。遇到异常域，程序仍可检查双方共有且有效的标识，但暂停报告新增、缺失和疑似换号，避免把解析不完整当成删除。工具不会修复论文，不核对文献真假、引用顺序和页码。合成文档只演示字段结构，未验证 Zotero 客户端的实际编辑兼容性。

## Sources and development

The implementation uses MoonBit core, Python's standard library and a small Node.js bridge. The optional chooser uses Tk. Reference material includes [Word field structure](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.fieldchar), [Word formatting switches](https://support.microsoft.com/en-us/word/format-field-results), [Zotero troubleshooting](https://www.zotero.org/support/kb/existing_citations_not_detected) and the [Zotero integration reference](https://github.com/zotero/zotero/blob/main/chrome/content/zotero/xpcom/integration.js). No code from Word or Zotero is bundled. This is an independent tool, unaffiliated with those projects.

Codex assisted with design and generated the local implementation, tests, examples and documentation. The CI workflow runs a dual-target test matrix and synthetic document checks. See [scope](SCOPE.md) and [MIT license](LICENSE).
