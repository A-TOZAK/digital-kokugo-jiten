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
             imiRuby[], reibunRuby[], kanren[], hyokiRuby, note], ... ]
  }
  文字列の中の 漢字{よみ} は画面側で <ruby> に展開する。
"""
import json, pathlib, sys, re, datetime, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from furigana import add_ruby, strip_ruby

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
DATA = ROOT / 'data'

head = json.load(open(WORK / 'headwords.json', encoding='utf-8'))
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
            entries[e['id']] = e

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
by_hyoki = collections.defaultdict(list)
for h in head['words']:
    by_hyoki[h['hyoki']].append(h['id'])
    by_hyoki[h['yomi']].append(h['id'])

def _has_okurigana(s):
    return bool(re.search(r'[一-鿿々][ぁ-ゟ]|[ぁ-ゟ][一-鿿々]', s))

rows = []
dropped_kanren = collections.Counter()
INCLUDE_MISSING = '--include-missing' in sys.argv
for h in head['words']:
    e = entries.get(h['id'])
    if not e:
        if not INCLUDE_MISSING:
            continue
        e = {'imi': [], 'reibun': [], 'kanren': []}
    imi = [add_ruby(s) for s in e.get('imi', [])]
    rei = [add_ruby(s) for s in e.get('reibun', [])]
    kan = []
    for k in e.get('kanren', []):
        k = k.strip()
        if k and k != h['hyoki'] and (k in by_hyoki):
            if k not in kan:
                kan.append(k)
        elif k:
            dropped_kanren[k] += 1
    hyoki_ruby = add_ruby(h['hyoki']) if h['hyoki'] != h['yomi'] else h['hyoki']
    # 見出しの読みは分かっているので、機械読みでなく正しい読みで置き換える（1語全体のルビ）
    if h['hyoki'] != h['yomi'] and re.search(r'[一-鿿々]', h['hyoki']):
        hyoki_ruby = f"{h['hyoki']}{{{h['yomi']}}}" if not _has_okurigana(h['hyoki']) else hyoki_ruby
    rows.append([
        h['id'], h['hyoki'], h['yomi'], h['sortKey'], h['row'], h['grade'], h['pos'], h['theme'],
        ','.join(h.get('tags', [])), h.get('kgrade', 0), imi, rei, kan, hyoki_ruby, h.get('note', ''),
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
