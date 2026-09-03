#!/usr/bin/env python3
"""執筆結果（work/entries/*.jsonl）の形の検査。中身の言葉は check_ai.py が見る。ここは形だけ。

- 同じ id が2つのファイルにある（あとのファイルが勝つ。消すか確かめる）
- 意味と例文の数がちがう
- 例文が短すぎる／長すぎる（8字未満・30字超）
- 関連する言葉が 2〜4 語でない
- 見出し語が headwords.json と食いちがう（見出しが変わった＝書き直し対象）
- 未執筆・余分（headwords にない id で、別名にも当たらないもの）

使い方: python3 scripts/audit_entries.py            # 全ファイル
        python3 scripts/audit_entries.py work/entries/batch_12.jsonl
"""
import collections
import glob
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
head = json.load(open(ROOT / 'work' / 'headwords.json', encoding='utf-8'))['words']
HW = {h['id']: h for h in head}
# 古い連番ID（g001 など）→ いまのID。build_data.py と同じ読み替え
ALT = {}
_im = ROOT / 'work' / 'id_map.json'
if _im.exists():
    ALT = json.loads(_im.read_text(encoding='utf-8'))

files = sys.argv[1:] or sorted(glob.glob(str(ROOT / 'work' / 'entries' / '*.jsonl')))
rows = []
where = collections.defaultdict(list)
broken = []
for f in files:
    name = pathlib.Path(f).name
    for n, line in enumerate(open(f, encoding='utf-8'), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            broken.append((name, n))
            continue
        e['_f'] = name
        rows.append(e)
        where[e['id']].append(name)

problems = collections.defaultdict(list)
dups = {i: fs for i, fs in where.items() if len(fs) > 1}
# 同じ id は「あとのファイルが勝つ」（build_data.py と同じ）。検査は勝った行だけに掛ける
last = {}
for e in rows:
    last[e['id']] = e
rows = list(last.values())
for e in rows:
    tag = f"{e['_f']} {e['id']} {e.get('hyoki', '')}"
    imi, rei, kan = e.get('imi', []), e.get('reibun', []), e.get('kanren', [])
    if not imi:
        problems['意味が空'].append(tag)
    if len(imi) != len(rei):
        problems['意味と例文の数がちがう'].append(tag)
    for r in rei:
        if len(r) < 8 or len(r) > 30:
            problems['例文の長さ'].append((tag, len(r), r))
    for m in imi:
        if not m.endswith('。'):
            problems['意味が。で終わらない'].append((tag, m))
    if not (2 <= len(kan) <= 4):
        problems['関連語の数'].append((tag, len(kan)))
    hid = e['id'] if e['id'] in HW else ALT.get(e['id'])
    if hid is not None and hid not in HW:
        hid = None
    if hid is None:
        problems['headwordsにないid（余分）'].append(tag)
    elif HW[hid]['hyoki'] != e.get('hyoki'):
        problems['見出しが食いちがう'].append((tag, '→', HW[hid]['hyoki']))

written = set()
for e in rows:
    written.add(e['id'] if e['id'] in HW else ALT.get(e['id']))
written = {w for w in written if w in HW}
missing = [h for h in head if h['id'] not in written]

print(f'ファイル {len(files)}／語 {len(rows)}／同じidが複数のファイルに {len(dups)}（あとのファイルが勝つ）／壊れた行 {len(broken)}／未執筆 {len(missing)}')
for k, v in problems.items():
    print(f'\n■ {k}: {len(v)} 件')
    for x in v[:15]:
        print('  ', x)
    if len(v) > 15:
        print(f'   … ほか {len(v) - 15} 件')
if missing:
    print('\n■ 未執筆:', ' '.join(f"{h['hyoki']}({h['id']})" for h in missing[:20]), '…' if len(missing) > 20 else '')
if broken:
    print('\n■ 壊れた行:', broken[:10])
