#!/usr/bin/env python3
"""ことわざ・故事成語・慣用句・四字熟語の執筆バッチを作る（work/batches/zkoto_NN.json）。

    python3 scripts/plan_kotowaza.py          # 90語ずつ
    python3 scripts/plan_kotowaza.py --dry    # 数だけ

拾うもの：headwords.json で kind（種類）が付いた語のうち、entries に由来つきの執筆がまだない語。
すでに意味がある語（推敲・起承転結など）は current を付けて「由来を足す・意味を確かめる」役で入れる。
出力先は work/entries/zkoto_NN.jsonl（既存の zfix_* と名前を分けて、上書き事故を防ぐ）。
"""
import json, pathlib, sys, collections

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
head = json.load(open(WORK / 'headwords.json', encoding='utf-8'))
ID_MAP = json.loads((WORK / 'id_map.json').read_text(encoding='utf-8')) if (WORK / 'id_map.json').exists() else {}
entries = {}
for f in sorted((WORK / 'entries').glob('*.jsonl')):
    for line in f.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get('id'):
            e['id'] = ID_MAP.get(e['id'], e['id'])
            if not e.get('yurai') and entries.get(e['id'], {}).get('yurai'):
                e['yurai'] = entries[e['id']]['yurai']
            entries[e['id']] = e

targets = [w for w in head['words'] if w.get('kind')]
todo = []
for w in targets:
    e = entries.get(w['id'], {})
    done = bool(e.get('imi')) and (w['kind'] != '故事成語' or bool(e.get('yurai'))) and (w['id'].startswith('z_') or e.get('yurai') or w['kind'] != '故事成語')
    if done:
        continue
    todo.append((w, e))
print('対象', len(targets), '／書く', len(todo), dict(collections.Counter(w['kind'] for w, _ in todo)))
if '--dry' in sys.argv:
    sys.exit(0)
PREFIX = 'zkoto'
for a in sys.argv:
    if a.startswith('--prefix='):
        PREFIX = a.split('=', 1)[1]   # 2回目以降は zkoto2 など。前の執筆結果（zkoto_NN.jsonl）を上書きしないため
bdir = WORK / 'batches'
for f in bdir.glob(f'{PREFIX}_*.json'):
    f.unlink()
SIZE = 90
for i in range(0, len(todo), SIZE):
    out = []
    for w, e in todo[i:i + SIZE]:
        item = {'id': w['id'], 'hyoki': w['hyoki'], 'yomi': w['yomi'], 'kind': w['kind'], 'grade': w['grade'],
                'hint': w.get('hint', ''), 'yomi_by_machine': w['id'].startswith('z_') and w['kind'] == '慣用句'}
        if e.get('imi'):
            item['reason'] = 'すでに載っている語。current の意味と例文を見て、この種類（' + w['kind'] + '）として正しければそのまま返し、足りなければ直す'
            item['current'] = {'imi': e.get('imi', []), 'reibun': e.get('reibun', []), 'kanren': e.get('kanren', [])}
        out.append(item)
    p = bdir / f'{PREFIX}_{i // SIZE + 1:02d}.json'
    p.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')
    print('wrote', p.name, len(out))
