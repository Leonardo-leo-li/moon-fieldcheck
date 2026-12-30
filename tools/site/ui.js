const el = id => document.getElementById(id);
const names = {
  ITEMS_CHANGED: '条目变更', ID_CHANGED: '疑似换号', ADDED: '新增', REMOVED: '缺失',
  DUPLICATE_CITATION_ID: '引文标识重复'
};
const notes = {
  '05_swap': '显示编号和引文数都没变，脚注里的条目地址变了。需要作者核实这次替换是否有意。',
  same_uri: '两个数字 ID 不同，但仍指向同一条目地址。存在有效地址时，程序优先比较地址集合。',
  new_id: '条目相同，引文标识变了。两侧各有一个候选，因此提示疑似换号，仍需人工确认。',
  cross: '脚注、尾注独立匹配。这次移动会分别显示一处缺失和一处新增。',
  duplicate: '脚注有重复标识，本区暂停对未配对引文的判断。正文中仍能定位缺失。',
  standard: '表格段落计入正文。脚注中有一处移动后更换了条目，尾注少了一处。'
};
const before = events.before;
const parse = (fn, a, b) => {
  const result = JSON.parse(fn(JSON.stringify(a), JSON.stringify(b)));
  if (!result.ok) throw Error('Unexpected fixture format');
  return result;
};

function compare(after, full) {
  const { compare, compareNotes } = engine.exports;
  const report = parse(compare, before.body, after.body);
  if (full) {
    report.notes = {};
    for (const part of ['footnotes', 'endnotes']) {
      report.notes[part] = parse(compareNotes, before[part], after[part]);
    }
  }
  return report;
}

function pair(key) {
  const custom = {
    same_uri: ['数字 ID　107', '数字 ID　108 · 地址相同'],
    new_id: ['引文标识　fnedit', '引文标识　rebuilt'],
    cross: ['脚注引文　SYNTH007', '移入尾注　SYNTH007'],
    duplicate: ['引文标识　fnedit', 'fnedit 出现两次']
  };
  return custom[key] || ['条目地址末尾　SYNTH007', '条目地址末尾　SYNTH008'];
}

function issueRow(region, event, warning) {
  function place(note, paragraph) {
    return !paragraph ? '—' : region + (note ? ' ' + note : '') + ' 第 ' + paragraph + ' 段';
  }
  const row = document.createElement('div');
  row.className = 'entry';
  const name = document.createElement('b');
  const code = document.createElement('code');
  const location = document.createElement('span');
  name.textContent = names[event.code] || '需要复核';
  code.textContent = event.code;
  location.textContent = warning
    ? (event.side === 'after' ? '修订稿 · ' : '原稿 · ') + place(event.note, event.paragraph)
    : place(event.before_note, event.before) + ' → ' + place(event.after_note, event.after);
  row.append(name, code, location);
  return row;
}

let includeNotes = location.hash === '#notes';
function render() {
  const key = el('case').value;
  const after = events[key];
  const report = compare(after, includeNotes);
  el('plain').setAttribute('aria-pressed', String(!includeNotes));
  el('full').setAttribute('aria-pressed', String(includeNotes));
  el('afterDoc').href = key + '.docx';
  el('marker').textContent = key === 'standard' ? '[8]' : '[7]';
  el('position').textContent = key === 'cross' ? '尾注 1 · 第 2 段'
    : key === 'standard' ? '脚注 1 · 第 1 段' : '脚注 2 · 第 2 段';
  const values = pair(key);
  el('sourceValue').textContent = values[0];
  el('targetValue').textContent = values[1];
  el('targetValue').className = key === 'same_uri' ? 'token' : 'token changed';
  el('beforeTotal').textContent = '共 ' + events.totals.before + ' 处引文';
  el('afterTotal').textContent = '共 ' + events.totals[key] + ' 处引文';

  const parts = [['正文', report]];
  if (includeNotes) parts.push(['脚注', report.notes.footnotes], ['尾注', report.notes.endnotes]);
  let changed = 0, warnings = 0, oldCount = 0, newCount = 0;
  const counts = [];
  el('rows').replaceChildren();
  for (const [name, section] of parts) {
    oldCount += section.before.citations;
    newCount += section.after.citations;
    counts.push(name + ' ' + section.before.citations + ' → ' + section.after.citations);
    changed += section.changes.length;
    warnings += section.issues.length;
    for (const event of section.changes) el('rows').append(issueRow(name, event, false));
    for (const event of section.issues) el('rows').append(issueRow(name, event, true));
  }
  el('summary').textContent = changed + ' 项变化' + (warnings ? ' · ' + warnings + ' 条提示' : '');
  el('coverage').textContent = '核对范围内的引文　' + oldCount + ' → ' + newCount;
  el('explain').textContent = includeNotes ? notes[key]
    : '当前只读正文。切换到「正文、脚注和尾注」，看看还会发现什么。';
  el('counts').textContent = counts.join('　 /　 ') + (includeNotes ? '' : '　 /　 脚注与尾注未查');
  const raw = JSON.stringify(report, null, 2);
  el('json').textContent = raw;
  el('save').href = 'data:application/json;charset=utf-8,' + encodeURIComponent(raw);
}
el('plain').onclick = () => { includeNotes = false; render(); };
el('full').onclick = () => { includeNotes = true; render(); };
el('case').onchange = render;
render();
