'use strict';
// Run the deployed script in a minimal DOM. Compare full JSON for each scope
// with independent command-line invocations on the downloadable DOCX files.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const vm = require('node:vm');
const build = path.resolve(__dirname, '../../_build');
const read = name => fs.readFileSync(path.join(build, name), 'utf8');
const cli = JSON.parse(read('site-check.json'));
const html = read('pages/index.html');
assert.match(html, /connect-src 'none'/);
assert.match(html, /International Digital Economy Academy/);
assert.doesNotMatch(html, /@@[A-Z]+@@|<script[^>]+src=|<input[^>]+type="file"/i);
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length, 1);
const options = [...html.matchAll(/<option value="(\w+)"/g)].map(m => m[1]);
assert.deepEqual(options, Object.keys(cli));
const expected = {
  '05_swap': ['ITEMS_CHANGED'],
  same_uri: [],
  new_id: ['ID_CHANGED'],
  cross: ['REMOVED', 'ADDED'],
  duplicate: ['REMOVED', 'DUPLICATE_CITATION_ID'],
  standard: ['REMOVED', 'ITEMS_CHANGED', 'ITEMS_CHANGED', 'REMOVED']
};

function load(hash) {
  function node() {
    return {
      children: [], setAttribute(k, v) { this[k] = v; },
      append(...kids) { this.children.push(...kids); }, replaceChildren() { this.children = []; }
    };
  }
  const fields = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], node()]));
  fields.case.value = options[0];
  const document = { getElementById: id => fields[id], createElement: node };
  vm.runInNewContext(scripts[0][1], { document, location: { hash } }, { timeout: 5000 });
  return fields;
}
const fields = load('');
assert.equal(fields.summary.textContent, '0 项变化');
assert.equal(load('#notes').summary.textContent, '1 项变化');
assert.equal(load('#unknown').summary.textContent, '0 项变化');

for (const key of options) {
  fields.case.value = key;
  fields.case.onchange();
  assert.equal(fields.afterDoc.href, key + '.docx');
  for (const full of [false, true]) {
    fields[full ? 'full' : 'plain'].onclick();
    const raw = fields.json.textContent;
    assert.doesNotMatch(raw, /fnedit|SYNTH|CSL_CITATION|zotero\.org|Synthetic example|EXAMPLE1/);
    const result = JSON.parse(raw);
    assert.deepEqual(result, cli[key][Number(full)], key);
    assert.equal(decodeURIComponent(fields.save.href.split(',')[1]), raw);
    const regions = full ? [result, result.notes.footnotes, result.notes.endnotes] : [result];
    const count = prop => regions.reduce((total, x) => total + x[prop].citations, 0);
    const codes = regions.flatMap(x => [...x.changes, ...x.issues].map(v => v.code));
    assert.equal(fields.coverage.textContent, '核对范围内的引文　' + count('before') + ' → ' + count('after'));
    assert.deepEqual(fields.rows.children.map(row => row.children[1].textContent), codes);
    if (full) {
      assert.deepEqual(codes, expected[key]);
      assert.equal(fields.beforeTotal.textContent, '共 ' + count('before') + ' 处引文');
      assert.equal(fields.afterTotal.textContent, '共 ' + count('after') + ' 处引文');
    }
    if (key === '05_swap' && full) {
      assert.equal(fields.marker.textContent, '[7]');
      assert.equal(fields.rows.children[0].children[2].textContent, '脚注 2 第 2 段 → 脚注 2 第 2 段');
    }
  }
}
console.log('PASS: 12 browser reports equal CLI output across six synthetic DOCX pairs and two scopes.');
