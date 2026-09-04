#!/usr/bin/env python3
"""見出し語（work/headwords.json）と執筆結果（work/entries/*.jsonl）を合わせて、
画面用データ data/words.js を組む。ふりがなはここで機械付けする。

    python3 scripts/build_data.py            # 全部組む
    python3 scripts/build_data.py --check    # 組まずに、足りない語・壊れた行だけ報告

data/words.js の形：
  window.KOKUGO_WORDS = {
    config:{editionLabel, count, built},
    themes:[{id,label}], pos:[...], grades:[1..6],
    words:[ [id, hyoki, yomi, sortKey, initialRow, grade, posLabel, themeId, tagsCsv, kgrade,
             imiRuby[], reibunRuby[], kanren[], hyokiRuby, note, en[], yuraiRuby], ... ]
  yurai … 故事成語の「もとになった話」（ない語は空文字）
  }
  文字列の中の 漢字{よみ} は画面側で <ruby> に展開する。
"""
import json, pathlib, sys, re, datetime, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from furigana import add_ruby, strip_ruby, CONFLICTS, reading_of, _align

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
DATA = ROOT / 'data'

head = json.load(open(WORK / 'headwords.json', encoding='utf-8'))
# 古い連番ID（g001 など）で書かれた執筆結果を、いまのID（g_見出し）に読み替える
ID_MAP = {}
_im = WORK / 'id_map.json'
if _im.exists():
    ID_MAP = json.loads(_im.read_text(encoding='utf-8'))
entries = {}
broken = []
for f in sorted((WORK / 'entries').glob('*.jsonl')):
    for ln, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            broken.append((f.name, ln, line[:40]))
            continue
        if e.get('id'):
            e['id'] = ID_MAP.get(e['id'], e['id'])
            # 由来は、あとのファイル（検品・手直し）に無くても消さない
            if not e.get('yurai') and entries.get(e['id'], {}).get('yurai'):
                e['yurai'] = entries[e['id']]['yurai']
            entries[e['id']] = e

def to_hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)

# 執筆後に落とす語
DROP_AFTER = set()
_da = WORK / 'drop_after.txt'
if _da.exists():
    for line in _da.read_text(encoding='utf-8').splitlines():
        if line.strip() and not line.startswith('#'):
            DROP_AFTER.add(line.strip())
head['words'] = [w for w in head['words'] if w['hyoki'] not in DROP_AFTER]

# 同じ見出し・同じ読み（片仮名／平仮名の違いだけ）の重複を1つにまとめる
# 国語研由来（k…）を土台にし、自作リスト（g…/t…）のタグと学年を引き継ぐ
_groups = collections.OrderedDict()
for w in head['words']:
    _groups.setdefault((w['hyoki'], to_hira(w['yomi']), w.get('note', '')), []).append(w)
_merged = []
_dropped_dup = []
for key, ws in _groups.items():
    if len(ws) == 1:
        _merged.append(ws[0]); continue
    base = next((w for w in ws if w['id'].startswith('k')), ws[0])
    for o in ws:
        if o is base:
            continue
        for t in o.get('tags', []):
            if t not in base['tags']:
                base['tags'].append(t)
        if not o['id'].startswith('k'):
            base['grade'] = o['grade']
        base['_alt_ids'] = base.get('_alt_ids', []) + [o['id']]
        _dropped_dup.append(o['id'])
    _merged.append(base)
head['words'] = _merged
print('重複をまとめた', len(_dropped_dup), '語', '／drop_after', len(DROP_AFTER), '語')

ids = [h['id'] for h in head['words']]
missing = [i for i in ids if i not in entries]
extra = [i for i in entries if i not in set(ids)]
print(f'見出し {len(ids)} 語／執筆済み {len(entries)} 語／未執筆 {len(missing)}／余分 {len(extra)}／壊れた行 {len(broken)}')
if broken:
    for b in broken[:20]:
        print('  壊れた行', b)
if '--check' in sys.argv:
    if missing:
        print('未執筆:', missing[:50])
    sys.exit(1 if (missing or broken) else 0)

# 関連語は「辞典に載っている語」に限る（載っていない語は落とす）
by_hyoki = collections.defaultdict(list)   # 見出し・読み・「漢字では」の形 → その語の見出し
for h in head['words']:
    by_hyoki[h['hyoki']].append(h['hyoki'])
    by_hyoki[to_hira(h['yomi'])].append(h['hyoki'])
    m = re.search(r'「(.+?)」', h.get('note', '') or '')
    if m:
        by_hyoki[m.group(1)].append(h['hyoki'])

def _has_okurigana(s):
    return bool(re.search(r'[一-鿿々][ぁ-ゟ]|[ぁ-ゟ][一-鿿々]', s))

# 英語の説明（外国につながる子のため）: work/en/en_*.jsonl … {"id":…, "en":[…]}（意味と同じ数）
EN = {}
for f in sorted((WORK / 'en').glob('en_*.jsonl')) if (WORK / 'en').exists() else []:
    for line in f.read_text(encoding='utf-8').splitlines():
        if line.strip():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get('id') and isinstance(e.get('en'), list):
                EN[ID_MAP.get(e['id'], e['id'])] = [str(x).strip() for x in e['en']]
rows = []
dropped_kanren = collections.Counter()
INCLUDE_MISSING = '--include-missing' in sys.argv
for h in head['words']:
    e = entries.get(h['id'])
    if (not e or not e.get('imi')) and h.get('_alt_ids'):
        for aid in h['_alt_ids']:
            if entries.get(aid, {}).get('imi'):
                e = entries[aid]; break
    if not e:
        if not INCLUDE_MISSING:
            continue
        e = {'imi': [], 'reibun': [], 'kanren': []}
    # 見出しの読みは分かっているので、漢字の並びごとに当てはめる（陸に上がった河童＝おか・紺屋＝こうや）。
    # 例文・由来の中に見出しがそのまま入っていれば、そこも同じ読みにする（機械読みの取りちがえを防ぐ）
    hw_ruby = _align(h['hyoki'], to_hira(h['yomi'])) if re.search(r'[一-鿿々]', h['hyoki']) else None
    def ruby_text(s):
        # 執筆者が 漢字{よみ} と書いた所はそのまま（機械が読みちがえる人名・古語のため）
        if '{' in s:
            return ''.join(p if re.fullmatch(r'[一-鿿々]+\{[^}]*\}', p) else ruby_text(p) for p in re.split(r'([一-鿿々]+\{[^}]*\})', s) if p)
        if hw_ruby and h['hyoki'] in s and len(h['hyoki']) >= 2:
            return hw_ruby.join(add_ruby(p) if p else '' for p in s.split(h['hyoki']))
        return add_ruby(s)
    imi = [ruby_text(s) for s in e.get('imi', [])]
    rei = [ruby_text(s) for s in e.get('reibun', [])]
    kan = []
    for k in e.get('kanren', []):
        k = k.strip()
        if not k:
            continue
        hits = by_hyoki.get(k) or by_hyoki.get(to_hira(k))
        if not hits:
            # 交ぜ書き（野さい・気づく）は読みでさがす
            hits = by_hyoki.get(reading_of(k))
        if hits:
            # 辞典の見出しの形にそろえる（「少し」→「すこし」）。同じ形が複数あれば最初のもの
            target = k if k in hits else hits[0]
            if target != h['hyoki'] and target not in kan:
                kan.append(target)
        else:
            dropped_kanren[k] += 1
    hyoki_ruby = add_ruby(h['hyoki']) if h['hyoki'] != h['yomi'] else h['hyoki']
    # 見出しの読みは分かっているので、機械読みでなく正しい読みで置き換える（1語全体のルビ）
    if h['hyoki'] != h['yomi'] and re.search(r'[一-鿿々]', h['hyoki']):
        hyoki_ruby = hw_ruby or (f"{h['hyoki']}{{{h['yomi']}}}" if not _has_okurigana(h['hyoki']) else hyoki_ruby)
    yomi_out = to_hira(h['yomi'])
    en = EN.get(h['id'], [])
    if len(en) != len(imi):
        en = en[:len(imi)] + [''] * max(0, len(imi) - len(en)) if en else []
    rows.append([
        h['id'], h['hyoki'], yomi_out, h['sortKey'], h['row'], h['grade'], h['pos'], h['theme'],
        ','.join(h.get('tags', [])), h.get('kgrade', 0), imi, rei, kan, hyoki_ruby, h.get('note', ''), en,
        ruby_text(e.get('yurai', '').strip()) if e.get('yurai') else '',
    ])

out = {
    'config': {'editionLabel': head.get('editionLabel', '第1版'), 'count': len(rows),
               'built': datetime.date.today().isoformat()},
    'themes': head['themes'], 'pos': head['pos'], 'subjects': head.get('subjects', []),
    'words': rows,
}
DATA.mkdir(exist_ok=True)
js = 'window.KOKUGO_WORDS = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n'
(DATA / 'words.js').write_text(js, encoding='utf-8')
print('wrote data/words.js', f'{len(js)/1024:.0f} KB', len(rows), '語')
print('落とした関連語（辞典にない語）上位:', dropped_kanren.most_common(30))
empty_ruby = sum(1 for r in rows for s in r[10] + r[11] if '{}' in s)
print('読みが取れなかった漢字（空ルビ）:', empty_ruby)
# 2つの解析器で読みが食い違った語（あとで人が見る）
seen = set(); lines = []
for s_, a, b, text in CONFLICTS:
    key = (s_, a, b, text)
    if key in seen:
        continue
    seen.add(key); lines.append(f'{s_}\t{a}\t{b}\t{text}')
(WORK / 'ruby_conflicts.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('読みの食い違い（work/ruby_conflicts.tsv）:', len(lines))
