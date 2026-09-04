#!/usr/bin/env python3
"""ことわざ等（work/entries/zkoto_*.jsonl）の英語の説明バッチを作る → work/en/batch_kNN.json（180語ずつ）
出力先は work/en/en_kNN.jsonl（build_data.py は en_*.jsonl を全部読む）。
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
head = {w['id']: w for w in json.load(open(WORK / 'headwords.json', encoding='utf-8'))['words']}
done = set()
for f in (WORK / 'en').glob('en_*.jsonl'):
    for line in f.read_text(encoding='utf-8').splitlines():
        if line.strip():
            try:
                done.add(json.loads(line)['id'])
            except Exception:
                pass
items = []
for f in sorted((WORK / 'entries').glob('zkoto*.jsonl')):
    for line in f.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        w = head.get(e['id'])
        if not w or e['id'] in done or not e.get('imi'):
            continue
        items.append({'id': e['id'], 'hyoki': w['hyoki'], 'yomi': w['yomi'], 'pos': w.get('kind', w['pos']), 'grade': w['grade'],
                      'tags': ','.join(w.get('tags', [])), 'note': '', 'imi': e['imi'], 'reibun': e.get('reibun', [])})
print('英語がまだない語', len(items))
if '--dry' in sys.argv:
    sys.exit(0)
PREFIX = 'k'
for a in sys.argv:
    if a.startswith('--prefix='):
        PREFIX = a.split('=', 1)[1]   # 2回目は k2 など（en_k01.jsonl を上書きしない）
SIZE = 180
for i in range(0, len(items), SIZE):
    p = WORK / 'en' / f'batch_{PREFIX}{i // SIZE + 1:02d}.json'
    p.write_text(json.dumps(items[i:i + SIZE], ensure_ascii=False, indent=0), encoding='utf-8')
    print('wrote', p.name, len(items[i:i + SIZE]))
