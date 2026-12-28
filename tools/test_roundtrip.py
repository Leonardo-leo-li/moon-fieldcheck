"""Black-box comparison of synthetic Word packages via the public CLI."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import subprocess,sys,json,hashlib,zipfile,re

root=Path(__file__).resolve().parents[1]
version=re.search(r'^version\s*=\s*"([^"]+)"', (root/'moon.mod').read_text(encoding='utf8'), re.M)[1]
def check_header(body):
    assert f'<header>MoonFieldCheck <span>{version}　/　离线对照</span>' in body
def python(*args):
    return subprocess.run([sys.executable,'-B',*args],cwd=root,capture_output=True,timeout=60)
def digest(files):
    return [hashlib.sha256(x.read_bytes()).digest() for x in files]
with TemporaryDirectory() as tmp:
    p=Path(tmp)
    python('tools/make_examples.py',p).check_returncode()
    a,b,report=p/'before.docx',p/'after.docx',p/'compare.html'
    orig=digest([a,b])
    run=python('tools/compare.py',a,b,'--html',report)
    run.check_returncode()
    d=json.loads(run.stdout)
    assert d['unchanged']==1 and not d['issues'] and d['before']['citations']==3 and d['after']['citations']==2
    assert d['before']['bibliographies']==d['after']['bibliographies']==1
    assert sorted((c['code'],c['before'],c['after']) for c in d['changes'])==[('ITEMS_CHANGED',4,4),('REMOVED',3,0)]
    body=report.read_text(encoding='utf8')
    check_header(body)
    assert '第 3 段' in body and '第 4 段' in body and '<script' not in body
    for marker in ['keep001','lost002','edit003','SYNTH','ADDIN',str(p)]:assert marker not in body+run.stdout.decode('utf8')
    old=report.read_bytes()
    assert python('tools/compare.py',b,a,'--html',report).returncode!=0
    assert report.read_bytes()==old and digest([a,b])==orig
    reverse=json.loads(python('tools/compare.py',b,a).stdout)
    assert {c['code'] for c in reverse['changes']}=={'ADDED','ITEMS_CHANGED'}
    same=json.loads(python('tools/compare.py',a,a).stdout)
    assert same['unchanged']==3 and not same['issues'] and not same['changes']
    malformed=subprocess.run(['node','tools/compare.cjs'],input=b'not-json',capture_output=True,cwd=root)
    assert malformed.returncode and not malformed.stdout
    print('PASS: DOCX to HTML; reverse and identity controls; no overwrite, script or fixture markers.')
    # Exercise exactly the commands available to authors, including the
    # body-only API on the same pair so hidden regressions are visible.
    folder=p/'notes'
    python('tools/make_examples.py',folder,'--notes').check_returncode()
    a,b,report=folder/'before.docx',folder/'after.docx',folder/'review.html'
    orig=digest([a,b])
    baseline=json.loads(python('tools/compare.py',a,b).stdout)
    assert baseline==d and 'notes' not in baseline
    run=python('tools/compare.py',a,b,'--notes','--html',report)
    run.check_returncode()
    result=json.loads(run.stdout)
    sections=result.pop('notes')
    assert result==baseline
    ft,en=sections['footnotes'],sections['endnotes']
    assert '跨区移动可能' in report.read_text(encoding='utf8')
    assert ft['before_notes']==ft['after_notes']==3 and ft['unchanged']==1
    assert ft['changes']==[dict(code='ITEMS_CHANGED',before_note=2,before=2,after_note=1,after=1)]
    assert en['before_notes']==1 and en['after_notes']==0
    assert en['changes']==[dict(code='REMOVED',before_note=1,before=1,after_note=0,after=0)]
    body=report.read_text(encoding='utf8')
    check_header(body)
    assert '脚注 2 · 第 2 段' in body and '尾注 1 · 第 1 段' in body
    assert '<script' not in body and digest([a,b])==orig
    for marker in ['fnkeep','fnedit','endgone','SYNTH','ADDIN',str(p),'Synthetic','ZOTERO_ITEM']:
        assert marker not in body+run.stdout.decode('utf8')
    reverse=json.loads(python('tools/compare.py',b,a,'--notes').stdout)['notes']
    assert reverse['endnotes']['changes'][0]['code']=='ADDED'
    assert reverse['footnotes']['changes'][0]['after_note']==2
    same=json.loads(python('tools/compare.py',a,a,'--notes').stdout)['notes']
    assert all(not r['issues'] and not r['changes'] for r in same.values())
    assert same['footnotes']['unchanged']==2 and same['endnotes']['unchanged']==1
    # A stale visible label can hide an item swap without changing counts.
    swap=folder/'same-label.docx'
    with zipfile.ZipFile(a) as source,zipfile.ZipFile(swap,'x') as target:
        for name in source.namelist():
            data=source.read(name)
            if name=='word/footnotes.xml':
                def labels(xml):
                    return [n.text for n in ET.fromstring(xml).iter('{*}t')]
                def text_runs(xml):
                    return [n.text for n in ET.fromstring(xml).findall('.//{*}t')]
                visible=text_runs(data)
                assert '[7]' in visible and data.count(b'SYNTH007')==1
                data=(data.replace(b'SYNTH007',b'SYNTH008')
                      .replace(b'"id":107',b'"id":108')
                      .replace(b'Synthetic example 7',b'Synthetic example 8'))
                assert text_runs(data)==visible
            target.writestr(name,data)
    swapped=json.loads(python('tools/compare.py',a,swap,'--notes').stdout)
    foot=swapped['notes']['footnotes']
    assert foot['before']['citations']==foot['after']['citations']==2
    assert foot['changes']==[dict(code='ITEMS_CHANGED',before_note=2,before=2,after_note=2,after=2)]
    assert not swapped['changes'] and not swapped['notes']['endnotes']['changes']
    assert all(not s['issues'] for s in [swapped,*swapped['notes'].values()])
    missing=folder/'private-missing.docx'
    with zipfile.ZipFile(a) as z,zipfile.ZipFile(missing,'x') as bad:
        for entry in z.namelist():
            if entry!='word/endnotes.xml':
                bad.writestr(entry,z.read(entry))
    dest=folder/'no-output.html'
    failure=python('tools/compare.py',missing,b,'--notes','--html',dest)
    assert failure.returncode==2 and not failure.stdout and not dest.exists()
    assert b'private-missing' not in failure.stderr and b'endgone' not in failure.stderr
    # A malformed field is local to its own note collection. It must not
    # suppress a genuine deletion in the body or another note kind.
    damaged=folder/'damaged.docx'
    with zipfile.ZipFile(a) as z,zipfile.ZipFile(damaged,'x') as bad:
        for entry in z.namelist():
            data=z.read(entry)
            if entry=='word/footnotes.xml':
                assert b'w:fldCharType="end"' in data
                data=data.replace(b'w:fldCharType="end"',b'w:fldCharType="separate"',1)
            bad.writestr(entry,data)
    warning=folder/'warning.html'
    problem=python('tools/compare.py',damaged,b,'--notes','--html',warning)
    problem.check_returncode()
    partial=json.loads(problem.stdout)
    assert partial['changes']==baseline['changes'] and partial['notes']['endnotes']==en
    ft_bad=partial['notes']['footnotes']
    assert ft_bad['changes']==ft['changes']
    assert {(i['note'],i['code']) for i in ft_bad['issues']}=={
        (3,'UNCLOSED_FIELD'),(3,'DUPLICATE_SEPARATE')}
    assert '脚注 3 · 第 1 段' in warning.read_text(encoding='utf8')
    sys.dont_write_bytecode=True
    from pick import run_pair
    assert run_pair(a,b,folder/'picker.html',notes=True)==(4,0)
    assert run_pair(a,b,folder/'picker-default.html')==(2,0)
    print('PASS: separate body / footnotes / endnotes, anchor order, renumbering, reverse, identity, privacy and missing part.')
