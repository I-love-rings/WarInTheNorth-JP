# 確認結果（review/out/*.tsv）と手作業の追加訳（manual_fixes.tsv）を統合し、
# 1) 確認単位ごとの最終訳 final.json
# 2) 適用ツール用 edits.tsv（ファイル・レコード・元の訳・新しい訳）
# 3) 変更箇所リスト（md / tsv）
# を作る。
import json, re, os, sys, csv, collections, glob
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/../work')   # 作業場所は work/（公開しない）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

GAME = 'C:\\Program Files (x86)\\Steam\\steamapps\\common\\LORWIN\\'
units = json.load(open('units.json', encoding='utf-8'))
byuid = {u['uid']: u for u in units}
font = set(json.load(open('font_common.json')))

def unesc(s):
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            n = s[i + 1]; out.append({'n': '\n', 't': '\t', 'r': '\r'}.get(n, n)); i += 2
        else: out.append(c); i += 1
    return ''.join(out)
def esc(s): return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\n', '\\n').replace('\r', '\\r')

# フォントにない全角記号 → 半角
FW = {'：': ':', '＋': '+', '＝': '=', '（': '(', '）': ')', '／': '/', '－': '-', '％': '%',
      '＃': '#', '＆': '&', '＊': '*', '＜': '<', '＞': '>', '［': '[', '］': ']', '，': ',', '．': '.', '；': ';', '＂': '"', '＇': "'", '’': "'", '‘': "'"}
FW.update({chr(0xFF10 + i): str(i) for i in range(10)})
FW.update({chr(0xFF21 + i): chr(0x41 + i) for i in range(26)})
FW.update({chr(0xFF41 + i): chr(0x61 + i) for i in range(26)})
def fwfix(s): return ''.join(FW.get(c, c) for c in s)

TAGRX = re.compile(r'\$\w+\([^)]*\)|\[/?color[^\]]*\]|%l?[a-z0-9]|\\n|\n')
def tags(s): return collections.Counter(m.group().lower() for m in TAGRX.finditer(s.replace('\\n', '\n')))

fixes = {}     # uid -> (new, category, note, source)
problems = []
def add_fix(uid, new, cat, note, src):
    if uid not in byuid: problems.append(('unknown uid', uid, src)); return
    if uid in fixes and fixes[uid][0] != new:
        problems.append(('conflict', uid, src, fixes[uid][3]))
    fixes[uid] = (new, cat, note, src)

for path in sorted(glob.glob('review/out/*_fixes.tsv')) + (['review/manual_fixes.tsv'] if os.path.exists('review/manual_fixes.tsv') else []):
    with open(path, encoding='utf-8', newline='') as f:
        lines = f.read().replace('\r', '').split('\n')
    for ln in lines[1:]:
        if not ln.strip(): continue
        p = ln.split('\t')
        if len(p) < 4: problems.append(('bad line', path, ln[:80])); continue
        uid, cat, old, new = p[0].strip(), p[1].strip(), p[2], p[3]
        note = p[4] if len(p) > 4 else ''
        u = byuid.get(uid)
        if u is None: problems.append(('unknown uid', uid, path)); continue
        if unesc(old) != u['ja'] and old != esc(u['ja']):
            problems.append(('old mismatch', uid, path))
        add_fix(uid, unesc(new), cat, note, os.path.basename(path))

# 仕上げの部分置換（review/post_fixes.tsv: uid, category, 置換前, 置換後, note）
if os.path.exists('review/post_fixes.tsv'):
    with open('review/post_fixes.tsv', encoding='utf-8', newline='') as f:
        for ln in f.read().replace('\r', '').split('\n')[1:]:
            if not ln.strip(): continue
            uid, cat, a, b, note = (ln.split('\t') + [''] * 5)[:5]
            u = byuid.get(uid)
            if u is None: problems.append(('post unknown uid', uid)); continue
            base = fixes[uid][0] if uid in fixes else u['ja']
            a, b = unesc(a), unesc(b)
            if a not in base: problems.append(('post not found', uid, a)); continue
            if uid in fixes:
                n0, c0, note0, src0 = fixes[uid]
                fixes[uid] = (base.replace(a, b), c0, note0 + '／' + note, src0 + '+post')
            else:
                fixes[uid] = (base.replace(a, b), cat, note, 'post_fixes.tsv')

# 最終訳
final = {}
log = []   # (uid, cat, old, new, note)
for u in units:
    old = u['ja']
    if u['uid'] in fixes:
        new, cat, note, src = fixes[u['uid']]
    else:
        new, cat, note, src = old, '', '', ''
    new2 = fwfix(new)
    if new2 != new and not cat:
        cat, note = '表示不可文字', 'フォントにない全角記号を半角に置き換え'
    new = new2
    if new != old:
        final[u['uid']] = new
        log.append((u['uid'], cat or 'その他', old, new, note))
        # 検証
        if u['uid'] in ('U08032', 'U11449'): continue   # EULA（英語原文をそのまま表示。既知）
        if tags(new) != tags(old) and tags(new) != tags(u['en']) and u['en'] != old:
            problems.append(('tag mismatch', u['uid'], dict(tags(old)), dict(tags(new))))
        bad = [c for c in set(new) if ord(c) >= 0x20 and ord(c) not in font]
        if bad: problems.append(('char not in font', u['uid'], ''.join(bad)))
        if '\t' in new: problems.append(('tab', u['uid']))

json.dump(final, open('final.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

# 確認単位のキー（build_units.py と同じ規則）
import importlib.util
spec = importlib.util.spec_from_file_location('bu', 'scripts/build_units_lib.py')
bu = importlib.util.module_from_spec(spec); spec.loader.exec_module(bu)
ukey2uid = {}
for u in units:
    ukey2uid[bu.ukey_of(u)] = u['uid']

rows = json.load(open('sdf_rows.json', encoding='utf-8'))
edits = []
nleaf = 0
for f, p, v, en, ja in rows:
    if not bu.is_pc(f): continue
    if ja is None: ja = ''
    uk = bu.ukey_from_row(f, p, en, ja)
    uid = ukey2uid.get(uk)
    if uid and uid in final:
        rel = f.replace('/', '\\').split('LORWIN\\', 1)[1]
        edits.append(('S', rel, p, ja, final[uid])); nleaf += 1
st = json.load(open('stf_rows.json', encoding='utf-8'))
STF = {'item_text': 'res\\gamedata\\items\\_bin\\pc64\\item_text_japanese.s2.stf',
       'skill_text': 'res\\gamedata\\skills\\_bin\\pc64\\skill_text_japanese.s2.stf',
       'pc_skill_text': 'res\\gamedata\\skills\\_bin\\pc64\\pc_skill_text_japanese.s2.stf'}
for base, rs in st.items():
    for k, en, ja in rs:
        uid = ukey2uid.get(('stf_' + base, '', en or '', ja or ''))
        if uid and uid in final:
            edits.append(('T', STF[base], k, ja, final[uid])); nleaf += 1
# 重複除去
seen = set(); out = []
for e in edits:
    if e in seen: continue
    seen.add(e); out.append(e)
os.makedirs('build', exist_ok=True)
with open('build/edits.tsv', 'w', encoding='utf-8', newline='\n') as f:
    f.write('# War in the North 日本語修正補完パッチ 編集データ（種別, ファイル, レコード, 元の訳, 新しい訳）\n')
    for k, rel, key, old, new in out:
        f.write('\t'.join([k, rel, esc(key), esc(old), esc(new)]) + '\n')

# 変更箇所リスト
order = {'未翻訳': 0, '誤訳': 1, '不自然': 2, 'Typo': 3, '表記揺れ': 4, '性別口調': 5, '表示不可文字': 6}
catname = {'cine': 'カットシーン', 'callouts': '掛け声', 'gui': 'UI', 'ui': 'UI', 'quest': 'クエスト', 'worldmap': '地図',
           'stf_item_text': 'アイテム', 'stf_skill_text': 'スキル', 'stf_pc_skill_text': 'スキル(PC)'}
log.sort(key=lambda x: (order.get(x[1], 9), x[0]))
SPK = {'hmal': 'エラダン', 'efem': 'アンドリエル', 'dmal': 'ファリン', 'elrd': 'エルロンド', 'bele': 'ベレラム', 'arag': 'アラゴルン',
       'arwe': 'アルウェン', 'bilb': 'ビルボ', 'tedd': 'テッダー', 'elro': 'エルロヒア', 'halb': 'ハルバラド', 'urgo': 'ウルゴスト',
       'ella': 'エルラダン', 'nord': 'ノルドリ', 'carn': 'カルン・ドゥームの兵', 'orc': 'オーク', 'luin': 'ルイン', 'gloi': 'グローイン',
       'gand': 'ガンダルフ', 'gori': 'ゴリン', 'sila': 'シランナ', 'angm': 'アングミール', 'buri': 'ブリ', 'rada': 'ラダガスト',
       'otto': 'オットー', 'giml': 'ギムリ', 'brun': 'ブルーニ', 'lego': 'レゴラス', 'barl': 'バーリマン', 'rowl': 'ローリー',
       'grof': 'グロフ', 'arme': 'アルメネル', 'gwai': 'グワイヒア', 'glor': 'グローヒリン', 'adal': 'アダルガー', 'hado': 'ハドール',
       'frod': 'フロド', 'elar': 'エララン', 'elmu': 'エルムンド', 'bara': 'バランソール', 'idon': 'イドナ', 'elau': 'エロール',
       'kila': 'キララン', 'sout': '南方人', 'mara': 'マラダン', 'harl': 'ハーリー', 'gala': 'ガラール', 'agan': 'アガンダール',
       'anar': '瀕死のドワーフ', 'saen': 'サエナスラ', 'thar': 'サルゾグ', 'witk': '魔王', 'sorc': '呪術使い'}
def speaker(u):
    if not u['sp']: return ''
    if u['cat'] == 'cine' and u['ctx'] and re.search(r'_p\d+$', u['ctx'][0]):
        return 'プレイヤー(選択肢)'
    return SPK.get(u['sp'], u['sp'])
with open('build/変更箇所リスト.tsv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f, delimiter='\t', lineterminator='\r\n')
    w.writerow(['区分', '種類', '話し手', '場所(ファイル:ID)', '英語原文', '修正前', '修正後', '理由', 'uid'])
    for uid, cat, old, new, note in log:
        u = byuid[uid]
        w.writerow([cat, catname.get(u['cat'], u['cat']), speaker(u), ' / '.join(u['ctx'][:2]), esc(u['en']), esc(old), esc(new), note, uid])
# Markdown 版（区分ごと。表示不可文字の一括置換は件数と例だけ）
def md(s): return esc(s).replace('|', '\\|')
with open('build/変更箇所リスト.md', 'w', encoding='utf-8', newline='\r\n') as f:
    cntc = collections.Counter(x[1] for x in log)
    f.write('# War in the North 日本語修正補完パッチ 変更箇所リスト\n\n')
    f.write('対象: PC 版「The Lord of the Rings: War in the North」（Steam 版 Legacy Edition）\n\n')
    f.write('同じ文が複数の場所（ファイル）で使われている場合は 1 行にまとめ、場所は最大 2 つまで載せています。全件の一覧は `変更箇所リスト.tsv`（Excel などで開けます）にあります。\n\n')
    f.write('| 区分 | 件数 |\n|---|---|\n')
    for c in sorted(cntc, key=lambda c: order.get(c, 9)): f.write('| %s | %d |\n' % (c, cntc[c]))
    f.write('| 合計 | %d |\n\n' % len(log))
    for c in sorted(cntc, key=lambda c: order.get(c, 9)):
        items = [x for x in log if x[1] == c]
        f.write('## %s（%d 件）\n\n' % (c, len(items)))
        if c == '表示不可文字':
            f.write('ゲームのフォントにない全角記号（：＋＝（）／－％ など）を、表示できる半角記号に置き換えました。以下は最初の 30 件の例です。\n\n')
            items = items[:30]
        f.write('| 種類 | 話し手 | 場所 | 英語原文 | 修正前 | 修正後 | 理由 |\n|---|---|---|---|---|---|---|\n')
        for uid, cat, old, new, note in items:
            u = byuid[uid]
            f.write('| %s | %s | %s | %s | %s | %s | %s |\n' % (catname.get(u['cat'], u['cat']), speaker(u), md(u['ctx'][0]) if u['ctx'] else '',
                    md(u['en']), md(old), md(new), md(note)))
        f.write('\n')
cnt = collections.Counter(x[1] for x in log)
print('fixes', len(fixes), 'changed units', len(final), 'edit lines', len(out), 'leaves', nleaf)
print(dict(cnt))
print('problems', len(problems))
for pr in problems[:60]: print('  ', pr)
json.dump(problems, open('build/problems.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
