#!/usr/bin/env python3
"""2周目検品（work/kenpin/result_*.json）の直し案を、執筆結果に反映する。

- verdict が fix で suggest（imi・reibun）がある語だけ取り込む
- 関連語（kanren）は今の執筆結果のまま
- 出力は work/entries/zz_kenpin_all.jsonl（同じ id は「あとのファイルが勝つ」ので、これが最終）
- 反映のあと check_ai.py と audit_entries.py を掛けること

使い方: python3 scripts/apply_kenpin.py            # 反映して数を出す
        python3 scripts/apply_kenpin.py --report   # 数と代表例だけ（書かない）
"""
import collections
import glob
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / 'work'
REPORT_ONLY = '--report' in sys.argv

idmap = json.loads((WORK / 'id_map.json').read_text(encoding='utf-8')) if (WORK / 'id_map.json').exists() else {}
head = {h['id']: h for h in json.load(open(WORK / 'headwords.json', encoding='utf-8'))['words']}

# いまの執筆結果（あとのファイルが勝つ。zz_kenpin_all.jsonl 自身は除く）
last = {}
for f in sorted((WORK / 'entries').glob('*.jsonl')):
    if f.name == 'zz_kenpin_all.jsonl':
        continue
    for line in f.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        e['id'] = idmap.get(e['id'], e['id'])
        last[e['id']] = e

results = sorted(glob.glob(str(WORK / 'kenpin' / 'result_*.json')))
total = ok = fix = 0
flags = collections.Counter()
applied, skipped = [], []
reasons = collections.defaultdict(list)
for rf in results:
    r = json.load(open(rf, encoding='utf-8'))
    for it in r.get('items', []):
        total += 1
        if it.get('verdict') != 'fix':
            ok += 1
            continue
        fix += 1
        for fl in it.get('flags', []):
            flags[fl] += 1
            if len(reasons[fl]) < 6:
                reasons[fl].append(f"{it.get('hyoki')}: {it.get('reason', '')[:60]}")
        sg = it.get('suggest') or {}
        wid = idmap.get(it['id'], it['id'])
        if not sg.get('imi') or not sg.get('reibun'):
            skipped.append((wid, it.get('hyoki'), 'suggest なし'))
            continue
        if len(sg['imi']) != len(sg['reibun']):
            skipped.append((wid, it.get('hyoki'), '意味と例文の数がちがう'))
            continue
        if wid not in head:
            skipped.append((wid, it.get('hyoki'), 'headwords にない（落とした語）'))
            continue
        cur = last.get(wid, {})
        applied.append({'id': wid, 'hyoki': head[wid]['hyoki'], 'imi': sg['imi'], 'reibun': sg['reibun'], 'kanren': cur.get('kanren', [])})

print(f'検品ファイル {len(results)}／語 {total}／ok {ok}／fix {fix}（{fix / total * 100:.1f}%）' if total else '検品ファイルなし')
print('観点ごと:', dict(flags))
for fl in sorted(reasons):
    print(f'  [{fl}]')
    for x in reasons[fl]:
        print('    ', x)
print(f'反映 {len(applied)}／反映できず {len(skipped)}')
for x in skipped[:20]:
    print('   ', x)

if not REPORT_ONLY:
    out = WORK / 'entries' / 'zz_kenpin_all.jsonl'
    out.write_text(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in applied), encoding='utf-8')
    print('wrote', out.relative_to(ROOT), len(applied))
