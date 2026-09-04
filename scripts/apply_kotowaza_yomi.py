#!/usr/bin/env python3
"""執筆者が返した読み（yomi）で work/kotowaza.tsv のよみ列を埋める／直す。

    python3 scripts/apply_kotowaza_yomi.py        # 直した語を表示して書き込む
    python3 scripts/apply_kotowaza_yomi.py --dry  # 表示だけ
そのあと build_wordlist.py → build_data.py を回す。
"""
import csv, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
got = {}
for f in sorted((WORK / 'entries').glob('zkoto_*.jsonl')):
    for line in f.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get('id', '').startswith('z_') and e.get('yomi'):
            got[e['id'][2:]] = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in e['yomi'].strip())
rows = list(csv.DictReader(open(WORK / 'kotowaza.tsv', encoding='utf-8'), delimiter='\t'))
head = {w['hyoki']: w['yomi'] for w in json.load(open(WORK / 'headwords.json', encoding='utf-8'))['words'] if w['id'].startswith('z_')}
changed = []
for r in rows:
    hy = r['表記']
    new = got.get(hy)
    if not new:
        continue
    old = r['よみ'] or head.get(hy, '')
    if new != old:
        changed.append((hy, old, new))
    r['よみ'] = new
for c in changed:
    print('%s\t%s → %s' % c)
print('直した読み', len(changed), '／執筆者の読みが届いた語', len(got), '／一覧', len(rows))
if '--dry' not in sys.argv:
    with open(WORK / 'kotowaza.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['表記', 'よみ', '種類', '学年', 'hint'], delimiter='\t')
        w.writeheader(); w.writerows(rows)
    print('wrote work/kotowaza.tsv')
