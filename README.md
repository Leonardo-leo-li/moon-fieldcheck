# MoonFieldCheck

**[立即体验 · 引文对照](https://leonardo-leo-li.github.io/moon-fieldcheck/)** · [直接查看含脚注和尾注的结果](https://leonardo-leo-li.github.io/moon-fieldcheck/#notes)

MoonFieldCheck 用 MoonBit 比较两份 Word 文稿中的 Zotero 引文域，标出条目变化和所在段落。

**脚注仍显示 `[7]`，引用的还是同一篇文献吗？** 在 `05_swap` 合成示例里，两版各有 6 处引文。只查正文时报告 0 项变化。切换到「正文、脚注和尾注」，就能看到脚注 2 第 2 段的条目替换。可下载合成 DOCX 和当前 JSON 报告复核。

[Try the live comparison](https://leonardo-leo-li.github.io/moon-fieldcheck/) with six synthetic revisions. The build extracts DOCX field events. Compiled MoonBit compares them in your browser when you switch scope or revision. No upload or installation is needed. [Reproduce the browser results](VERIFICATION.md#interactive-comparison).

[Mooncakes 0.2.1](https://mooncakes.io/docs/Leonardo-leo-li/moon-fieldcheck@0.2.1) · [Verification](VERIFICATION.md) · [Runnable example](cmd/notes/main.mbt) · [Expected output](cmd/notes/expected.txt)

Add the library to an existing MoonBit project.

```sh
moon add Leonardo-leo-li/moon-fieldcheck@0.2.1
```

Run the examples below from the root of this repository or the extracted 0.2.1 package.

Compare two Word drafts locally for missing or changed Zotero citation fields. MoonBit reconstructs nested field instructions, identifies comparable citations and reports structural issues. The report includes locations and counts, without manuscript text or source IDs. A missing field may have been deliberately removed.

Version 0.2.1 reads the HTML report header from `moon.mod` and includes the synthetic comparison demo. The citation comparison API is unchanged.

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

## Check footnotes and endnotes

Build the JS adapter from the same checkout before comparing notes. The default command continues to compare only the body. To try the three-section report with a fresh synthetic pair, run the following.

```sh
moon build --target js --release preview
python3 -B tools/make_examples.py _build/example-notes --notes
python3 -B tools/compare.py _build/example-notes/before.docx _build/example-notes/after.docx --notes --html _build/example-notes/review.html
```

The example renumbers notes and deliberately stores them in a different order from their anchors. Check the changed citation at footnote 2, paragraph 2 in the original and footnote 1, paragraph 1 in the revision. The original endnote 1, paragraph 1 no longer has a counterpart. Another footnote citation keeps the same item despite moving. For your own drafts, replace the two paths in the last command and choose an unused report path.

## How to use the result

The [MoonBit API and event schema](CORE.md) work without the Word adapter. [The adapter](DOCX.md) reads the main DOCX part and optionally the referenced note parts, feeding field events to the compiled core via stdin. It includes table paragraphs, skips tracked deletions and does not cover headers or bibliography contents. It rejects unsupported structures. A plain-text reference no longer carries an active field. Missing or ambiguous IDs limit what can be established. Check both originals before attributing a change. Do not share real documents, intermediate events or private reports in public issues.

## 中文速查

0.2.1 生成的 HTML 报告从 `moon.mod` 读取版本号，修正了旧版页眉误标。已有报告保留原样，需要新页眉时请另选文件名重新生成。

默认核对正文，表格内的段落也计数。需要检查脚注和尾注时，运行命令加上 `--notes`，或在本地文件选择器中选择同时核对。脚注、尾注分别按它们在正文中的出现顺序编号，每条注释内部的段落从 1 开始计数。若 Word 按节重新编号，请按正文锚点核对。正文、脚注、尾注各自匹配，同一引文从正文移入脚注可能分别显示缺失与新增。

先看异常提示，再对照两份原文。遇到异常域，程序仍可检查该区域两侧共有且有效的标识，但暂停该区域的新增、缺失和疑似换号判断。工具不会修复论文，不核对文献真假、引用顺序和页码。合成文档只演示字段结构，未验证 Word 与 Zotero 客户端的实际编辑兼容性。

## Sources and development

The implementation uses MoonBit core, Python's standard library and a small Node.js bridge. The optional chooser uses Tk. Reference material includes [Word field structure](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.fieldchar), [Word formatting switches](https://support.microsoft.com/en-us/word/format-field-results), [Zotero troubleshooting](https://www.zotero.org/support/kb/existing_citations_not_detected) and the [Zotero integration reference](https://github.com/zotero/zotero/blob/main/chrome/content/zotero/xpcom/integration.js). No code from Word or Zotero is bundled. This is an independent tool, unaffiliated with those projects.

Codex assisted with design and generated the local implementation, tests, examples and documentation, including the optional footnote and endnote comparison. The CI workflow runs a dual-target test matrix and synthetic document checks. See [scope](SCOPE.md) and [MIT license](LICENSE).
