#!/usr/bin/env python3
"""書き直しバッチを作る。

    python3 scripts/make_fix_batch.py zfix_01 k4500 k16370 ...
    python3 scripts/make_fix_batch.py zfix_01 --from-file ids.txt

work/batches/zfix_01.json に、指定IDの見出し情報（hint に「漢字では」を含む）と、
いま書いてある意味・例文を「current」として付けて出す。執筆結果は work/entries/zfix_01.jsonl に書かせる。
entries/ は名前順に読まれ、あとのファイルが前を上書きするので、zfix_* は batch_* より後に効く。
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
name = sys.argv[1]
ids = []
if '--from-file' in sys.argv:
    ids = [l.strip() for l in open(sys.argv[sys.argv.index('--from-file') + 1], encoding='utf-8') if l.strip()]
else:
    ids = sys.argv[2:]
head = json.load(open(WORK / 'headwords.json', encoding='utf-8'))
THEME = {t['id']: t['label'] for t in head['themes']}
byid = {w['id']: w for w in head['words']}
entries = {}
for f in sorted((WORK / 'entries').glob('*.jsonl')):
    for line in f.read_text(encoding='utf-8').splitlines():
        if line.strip():
            try:
                e = json.loads(line); entries[e['id']] = e
            except json.JSONDecodeError:
                pass
out = []
for i in ids:
    w = byid.get(i)
    if not w:
        print('unknown id', i); continue
    hint = w['hint']
    if w['note']:
        hint = (w['note'] + '。 ' + hint) if hint else w['note']
    cur = entries.get(i, {})
    out.append({'id': w['id'], 'hyoki': w['hyoki'], 'yomi': w['yomi'], 'pos': w['pos'], 'grade': w['grade'],
                'theme': THEME[w['theme']], 'tags': w['tags'], 'hint': hint,
                'current': {'imi': cur.get('imi', []), 'reibun': cur.get('reibun', []), 'kanren': cur.get('kanren', [])}})
p = WORK / 'batches' / f'{name}.json'
p.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')
print('wrote', p, len(out))
