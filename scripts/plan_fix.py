#!/usr/bin/env python3
"""全バッチが終わったあとに、書き直し・書き足しが要る語を集めて zfix バッチを作る。

    python3 scripts/plan_fix.py            # work/batches/zfix_NN.json を作る（100語ずつ）
    python3 scripts/plan_fix.py --dry      # 数と内訳だけ

拾うもの
  A 未執筆 … 見出し語にあるのに entries にない（バッチの区切り直しで落ちた語・あとから足した語）
  B 見出し違い … 執筆時の hyoki と、いまの見出しが違う（かな→漢字にした語など。例文も見出しに合わせて直す）
  C 同音異義の取り違えの疑い … 「漢字では」の注記があり同じ読みの別語もある語で、注記なしのバッチ（01〜12）で書かれたもの
zfix の1語には current（いまの意味・例文）と reason を付ける。
"""
import json, pathlib, sys, collections, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
head = json.load(open(WORK / 'headwords.json', encoding='utf-8'))
THEME = {t['id']: t['label'] for t in head['themes']}
ID_MAP = json.loads((WORK / 'id_map.json').read_text(encoding='utf-8')) if (WORK / 'id_map.json').exists() else {}
DROP_AFTER = set()
if (WORK / 'drop_after.txt').exists():
    DROP_AFTER = {l.strip() for l in (WORK / 'drop_after.txt').read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')}


def to_hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


words = [w for w in head['words'] if w['hyoki'] not in DROP_AFTER]
byid = {w['id']: w for w in words}

# 執筆結果（どのファイルから来たかも持つ）
entries = {}
src = {}
for f in sorted((WORK / 'entries').glob('*.jsonl')):
    for line in f.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not e.get('id'):
            continue
        e['id'] = ID_MAP.get(e['id'], e['id'])
        entries[e['id']] = e
        src[e['id']] = f.name

# 重複（同じ見出し・同じ読み・同じ注記）は build_data と同じ考え方で1つに
groups = collections.OrderedDict()
for w in words:
    groups.setdefault((w['hyoki'], to_hira(w['yomi']), w.get('note', '')), []).append(w)
alive = []
covered = set()
for key, ws in groups.items():
    base = next((w for w in ws if w['id'].startswith('k')), ws[0])
    alive.append(base)
    for o in ws:
        if o is not base and entries.get(o['id'], {}).get('imi'):
            covered.add(base['id'])

by_yomi = collections.Counter(w['yomi'] for w in alive)
fix = []
for w in alive:
    e = entries.get(w['id'])
    if (not e or not e.get('imi')) and w['id'] not in covered:
        fix.append((w, 'A 未執筆。新しく書く'))
        continue
    if not e:
        continue
    if e.get('hyoki') and e['hyoki'] != w['hyoki']:
        fix.append((w, f"B 見出しが「{e['hyoki']}」から「{w['hyoki']}」に変わった。意味と例文を新しい見出しに合わせて直す（例文には見出し語をそのまま入れる）"))
        continue
    if w.get('note') and by_yomi[w['yomi']] >= 2 and src.get(w['id'], '') in {f'batch_{i:02d}.jsonl' for i in range(1, 13)}:
        fix.append((w, f"C 同じ読みの別の語がある。この語は{w['note']}。いまの意味がその語になっているか確かめ、違えば書き直す"))

counts = collections.Counter(r[0] for _, r in fix)
print('書き直し・書き足し', len(fix), dict(counts))
if '--dry' in sys.argv:
    for w, r in fix[:80]:
        print(w['id'], w['hyoki'], r[:30])
    sys.exit(0)

bdir = WORK / 'batches'
for f in bdir.glob('zfix_*.json'):
    f.unlink()
SIZE = 100
for i in range(0, len(fix), SIZE):
    out = []
    for w, r in fix[i:i + SIZE]:
        hint = w['hint']
        if w.get('note'):
            hint = (w['note'] + '。 ' + hint) if hint else w['note']
        cur = entries.get(w['id'], {})
        out.append({'id': w['id'], 'hyoki': w['hyoki'], 'yomi': w['yomi'], 'pos': w['pos'], 'grade': w['grade'],
                    'theme': THEME[w['theme']], 'tags': w['tags'], 'hint': hint, 'reason': r,
                    'current': {'imi': cur.get('imi', []), 'reibun': cur.get('reibun', []), 'kanren': cur.get('kanren', [])}})
    p = bdir / f'zfix_{i // SIZE + 1:02d}.json'
    p.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')
    print('wrote', p.name, len(out))
