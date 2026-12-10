# 適用後のファイルを元ファイルと比べ、build/edits.tsv どおりに日本語だけが変わっているか確かめる
# python tools\verify_patch.py <適用後のゲームフォルダ（絶対パス）> [元のファイルのフォルダ（既定: work\original_backup）]
import sys, os, json
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/../work')   # 作業場所は work/（公開しない）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdflib import Sdf, walk_records
from stflib import Stf
def unesc(s):
    out=[];i=0
    while i<len(s):
        c=s[i]
        if c=='\\' and i+1<len(s): out.append({'n':'\n','t':'\t','r':'\r'}.get(s[i+1],s[i+1])); i+=2
        else: out.append(c); i+=1
    return ''.join(out)
target = sys.argv[1]; orig = sys.argv[2] if len(sys.argv) > 2 else 'original_backup'
edits = {}
for ln in open('build/edits.tsv', encoding='utf-8'):
    if ln.startswith('#'): continue
    k, rel, key, old, new = ln.rstrip('\n').split('\t')
    edits.setdefault(rel, {})[(unesc(key), unesc(old))] = unesc(new)
bad = changed = same = 0
for rel, ed in sorted(edits.items()):
    if not os.path.exists(os.path.join(target, rel)): print('SKIP(missing)', rel.split(chr(92))[-1]); continue
    a, b = os.path.join(orig, rel), os.path.join(target, rel)
    if rel.endswith('.stf'):
        ta = Stf(a).table(); tb = Stf(b).table()
        assert len(ta) == len(tb), rel
        for (ka, va), (kb, vb) in zip(ta, tb):
            exp = ed.get((ka, va), va)
            if kb != ka or vb != exp: bad += 1; print('BAD', rel, ka)
            elif vb != va: changed += 1
            else: same += 1
        continue
    ra = walk_records(Sdf(a), {}); rb = walk_records(Sdf(b), {})
    assert len(ra) == len(rb), rel
    for (pa, la), (pb, lb) in zip(ra, rb):
        assert pa == pb, rel
        p = '/'.join(pa)
        for lang in set(la) | set(lb):
            va = la.get(lang, (None, None, None))[1]; vb = lb.get(lang, (None, None, None))[1]
            if lang == 'Japanese':
                exp = ed.get((p, va if va is not None else ''), va)
                if (vb or '') != (exp or ''): bad += 1; print('BAD', rel, p, repr(vb)[:60], repr(exp)[:60])
                elif (vb or '') != (va or ''): changed += 1
                else: same += 1
            elif va != vb: bad += 1; print('BAD other lang', rel, p, lang)
print('bad', bad, 'changed', changed, 'same', same)
