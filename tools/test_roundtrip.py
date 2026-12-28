"""Black-box comparison of synthetic Word packages via the public CLI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,sys,json,hashlib

root=Path(__file__).resolve().parents[1]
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
