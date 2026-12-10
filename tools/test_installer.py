# 適用ツール（installer\WitNJPFix.exe + installer\edits.tsv）を work\test_pub の複製で試す。
# 元のファイル: work\original_backup（MOD あり）、work\test_no_mod\vanilla_copy（MOD なし）、旧版ツール: work\old_installer
# A: MOD あり（original_backup）  install → 検証 → uninstall で完全一致
# B: 控えのファイルがない状態での uninstall（old_text.tsv から訳文だけ戻す）
# C: 旧版ツールで適用済みの状態 → 新版で install（すべて適用済み）→ 新版で uninstall で完全一致
# D: MOD なし（test_no_mod\vanilla_copy）install → 検証 → uninstall で完全一致
import os, sys, shutil, subprocess, hashlib
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/../work')   # 作業場所は work/（公開しない）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdflib import Sdf, walk_records
from stflib import Stf

INST = os.path.abspath('../installer')
T = os.path.abspath('test_pub')
rels = sorted({ln.split('\t')[1] for ln in open('build/edits.tsv', encoding='utf-8') if not ln.startswith('#')})

def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()

def setup(name, src):
    g = os.path.join(T, name)
    if os.path.exists(g): shutil.rmtree(g)
    os.makedirs(g)
    open(os.path.join(g, 'witn.exe'), 'wb').write(b'dummy')
    n = 0
    for r in rels:
        s = os.path.join(src, r)
        if not os.path.exists(s): continue
        d = os.path.join(g, r); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(s, d); n += 1
    print(f'[{name}] {n} files from {src}')
    return g

def run(exe_dir, cmd, g):
    r = subprocess.run([os.path.join(exe_dir, 'WitNJPFix.exe'), cmd, g], capture_output=True)
    out = r.stdout.decode('utf-8', 'replace').strip().splitlines()
    print(f'  {cmd}: rc={r.returncode} | ' + ' / '.join(out[1:]))
    return r.returncode

def verify(g, orig):
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'verify_patch.py'), g, orig], capture_output=True)
    print('  verify:', r.stdout.decode('utf-8', 'replace').strip().splitlines()[-1])

def identical(g, src):
    bad = [r for r in rels if os.path.exists(os.path.join(src, r)) and sha(os.path.join(g, r)) != sha(os.path.join(src, r))]
    print('  identical to original:', 'OK' if not bad else f'NG {len(bad)} files')

def jp_texts(path):
    if path.endswith('.stf'): return Stf(path).table()
    return [('/'.join(p), l.get('Japanese', (None, None))[1]) for p, l in walk_records(Sdf(path))]

def same_text(g, src):
    bad = [r for r in rels if os.path.exists(os.path.join(src, r)) and jp_texts(os.path.join(g, r)) != jp_texts(os.path.join(src, r))]
    print('  Japanese text equal to original:', 'OK' if not bad else f'NG {len(bad)} files')

# A
g = setup('A_mod', 'original_backup')
run(INST, 'install', g); verify(g, 'original_backup'); run(INST, 'status', g)
run(INST, 'install', g)
run(INST, 'uninstall', g); identical(g, 'original_backup'); print('  backup removed:', not os.path.exists(os.path.join(g, 'WitNJPFix_backup')))
# B
g = setup('B_nobackup', 'original_backup')
run(INST, 'install', g)
b = os.path.join(g, 'WitNJPFix_backup')
shutil.rmtree(os.path.join(b, 'res'))   # 控えのファイルだけ消す（manifest.tsv と old_text.tsv は残す）
run(INST, 'uninstall', g); same_text(g, 'original_backup'); run(INST, 'status', g)
# C
g = setup('C_oldver', 'original_backup')
OLD = os.path.abspath('old_installer')
run(OLD, 'install', g)
run(INST, 'install', g); run(INST, 'status', g)
run(INST, 'uninstall', g); identical(g, 'original_backup')
# D
g = setup('D_nomod', 'test_no_mod/vanilla_copy')
run(INST, 'install', g); verify(g, 'test_no_mod/vanilla_copy'); run(INST, 'status', g)
run(INST, 'uninstall', g); identical(g, 'test_no_mod/vanilla_copy')
