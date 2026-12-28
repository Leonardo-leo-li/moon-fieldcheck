// Synthetic note revisions with known edits, numbering and empty notes.
// This is a black-box check of the public JS export with no DOCX dependency.
'use strict';
const assert = require('node:assert/strict');
const {compareNotes} = require('../_build/js/release/build/preview/preview.js');
const id = n => 'PRIVATE_SYNTHETIC_' + n;
function note(n, item, paragraph) {
  const payload = {citationID: id(n), citationItems: [{id: item, itemData:{title:id(12345)}}]};
  const instr = ' ADDIN ZOTERO_ITEM CSL_CITATION ' + JSON.stringify(payload);
  const cut = 1 + n % (instr.length - 1);
  return [['begin',paragraph,''],['instr',paragraph,instr.slice(0,cut)],
          ['instr',paragraph,instr.slice(cut)],['separate',paragraph,''],['end',paragraph,'']];
}
function compare(a, b) {
  const raw = compareNotes(JSON.stringify(a), JSON.stringify(b));
  assert(!raw.includes('PRIVATE_SYNTHETIC_') && !raw.includes('CSL_CITATION'));
  return JSON.parse(raw);
}
for (const count of [1, 8, 64, 512]) {
  const original = [], revised = [[]], expected = [];
  for (let n=1; n<=count; n++) original.push(note(n, n, 1+n%3));
  for (let n=count; n>0; n--) {
    const changed = n%4 === 0;
    if (changed) expected.push([n, 1+n%3, revised.length+1, 1+n%7]);
    revised.push(note(n, changed ? n+count : n, 1+n%7));
  }
  const r = compare(original, revised);
  assert.equal(r.ok, true);
  assert.deepEqual(r.issues, []);
  assert.equal(r.before_notes, count);
  assert.equal(r.after_notes, count+1);
  assert.equal(r.unchanged, count-expected.length);
  const actual = r.changes.map(c=>{
    assert.equal(c.code,'ITEMS_CHANGED');
    return [c.before_note, c.before, c.after_note, c.after];
  }).sort((a,b)=>a[0]-b[0]);
  assert.deepEqual(actual, expected.reverse());
  const control = compare(original, original);
  assert.equal(control.unchanged, count);
  assert.deepEqual(control.changes, []);
  console.log('Notes:',count,'unchanged:',r.unchanged,'relocated item changes:',actual.length);
}
const split = note(1,1,1);
const invalid = compare([split.slice(0,-1),split.slice(-1)], []);
assert(invalid.issues.some(i => i.note===1 && i.code==='UNCLOSED_FIELD'));
assert(invalid.issues.some(i => i.note===2));
assert.deepEqual(invalid.changes,[]);
console.log('Separate note stacks and private markers checked.');
