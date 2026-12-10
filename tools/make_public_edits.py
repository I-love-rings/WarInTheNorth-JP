# build/edits.tsv（元の訳の文そのものを含む）から、公開・配布用の edits.tsv を作る。
# - 元の訳は UTF-16LE の SHA-256 先頭 32 桁（大文字）に置き換える（公式訳の文を同梱しない）
# - 新しい訳が同じレコードの英語の文（’‘ は ' に置き換えたもの）と同じ長文（EULA）は "<<ENGLISH>>" に置き換える（英語原文を同梱しない）
import os, sys, hashlib
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/../work')   # 作業場所は work/（公開しない）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdflib import Sdf, walk_records

def unesc(s):
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s): out.append({'n': '\n', 't': '\t', 'r': '\r'}.get(s[i + 1], s[i + 1])); i += 2
        else: out.append(c); i += 1
    return ''.join(out)

def th(s): return hashlib.sha256(s.encode('utf-16-le')).hexdigest().upper()[:32]

ENGLISH_MIN = 200   # これより長い文だけを英語参照にする
eng_cache = {}
def english(rel):
    if rel not in eng_cache:
        m = {}
        for p, langs in walk_records(Sdf(os.path.join('original_backup', rel))):
            if 'English' in langs and langs['English'][1] is not None: m['/'.join(p)] = langs['English'][1]
        eng_cache[rel] = m
    return eng_cache[rel]

def main(src='build/edits.tsv', dst='../installer/edits.tsv'):
    out = ['# War in the North 日本語修正補完パッチ 編集データ（種別, ファイル, レコード, 元の訳のハッシュ, 新しい訳。<<ENGLISH>> は同じレコードの英語の文で ’‘ を \' にしたもの）']
    n_eng = 0
    for ln in open(src, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln or ln.startswith('#'): continue
        k, rel, key, old, new = ln.split('\t')
        newt = unesc(new)
        if k == 'S' and len(newt) >= ENGLISH_MIN and (english(rel).get(unesc(key)) or '').translate({0x2019: "'", 0x2018: "'"}) == newt:
            new = '<<ENGLISH>>'; n_eng += 1
        out.append('\t'.join([k, rel, key, th(unesc(old)), new]))
    with open(dst, 'w', encoding='utf-8', newline='\n') as f: f.write('\n'.join(out) + '\n')
    print('public edits:', len(out) - 1, 'lines, english refs:', n_eng, '->', dst)

if __name__ == '__main__': main(*sys.argv[1:])
