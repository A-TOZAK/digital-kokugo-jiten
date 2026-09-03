#!/usr/bin/env python3
"""混ぜ書き（たん生日・注しゃ・野さい・金ぞく）を機械で見つけて、漢字に直す。

しくみ：辞典の見出し語のうち「漢字2字以上・全部が小学校で習う漢字」の語について、
ふりがな（data/words.js の 漢字{よみ} の形）から「一部の漢字だけをかなにした形」（変種）を作り、
意味・例文・関連語の中にその変種があれば見つける。こん虫・けんび鏡・ねん土・ろう下のように
中学校以上の漢字を含む語は変種を作らない（教科書表記として残す）。

使い方: python3 scripts/check_mazegaki.py            # 見つけたものを出す
        python3 scripts/check_mazegaki.py --fix      # work/entries/zz_mazegaki.jsonl に直したものを書く（あとのファイルが勝つ）
"""
import collections
import glob
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / 'work'
FIX = '--fix' in sys.argv

src = (ROOT / 'data' / 'words.js').read_text(encoding='utf-8')
data = json.loads(src[src.index('{'):src.rindex('}') + 1])
words = data['words']

# 見出し語のふりがな付き表記 → 変種
RUBY = re.compile(r'([一-鿿々]+)\{([^}]*)\}')
KANJI = re.compile(r'[一-鿿々]')
variants = {}   # 変種 → 正しい表記
# 直さないもの：教科書の表記（友だち・朝ごはん）／動詞の活用と同じ形（切って・勝って）／かなが1字で別の語に当たるもの（みの上）
SAFE_SKIP = {'大ぜい', '友だち', '朝ごはん', '昼ごはん', '夕ごはん', '神さま', 'お月さま', '切って', '勝って', '明した', '目した',
             'みの上', '水よう', '言いつける', '言いつけ', '思いつく', '考えつく', '書きとめる', '引きつける', '生きもの',
             '足もと', '手もと', '大そう', 'あくる日', '入れもの', 'いれ物'}
# 機械の推定が別の語に当たるものは、正しい語へ
MANUAL = {'よう日': '曜日'}
for r in words:
    hyoki, hruby, kgrade = r[1], r[13], r[9]
    if not KANJI.search(hyoki) or kgrade is None or kgrade > 6:
        continue
    parts = []   # [(kanji_or_kana, reading_or_None)]
    pos = 0
    for m in RUBY.finditer(hruby):
        if m.start() > pos:
            parts.append((hruby[pos:m.start()], None))
        parts.append((m.group(1), m.group(2)))
        pos = m.end()
    if pos < len(hruby):
        parts.append((hruby[pos:], None))
    kanji_parts = [i for i, (s, y) in enumerate(parts) if y]
    # 漢字のかたまりが1つだけでも、2字以上なら「1字だけかな」の変種は作れない（読みが字ごとに分からない）
    # → 語全体では作れないので、かたまりが2つ以上ある語（誕生{たんじょう}日{び} など）だけを対象にする
    if len(kanji_parts) < 2 or len(KANJI.findall(hyoki)) < 2:
        continue
    for i in kanji_parts:
        v = ''.join((y if j == i else s) for j, (s, y) in enumerate(parts))
        if v == hyoki or not KANJI.search(v) or len(v) < 3:
            continue
        variants.setdefault(v, hyoki)

# よく出る「1字＋かな」の混ぜ書きは、ふりがなの塊が1つでも作れる（時こく・牛にゅう・野さい など）
# → 2字熟語で、2字とも小学校の漢字の語は、後ろ1字をかなにした形も見る。読みは辞典の yomi から取る
for r in words:
    hyoki, yomi, kgrade = r[1], r[2], r[9]
    if len(hyoki) != 2 or not all(KANJI.match(c) for c in hyoki) or kgrade is None or kgrade > 6:
        continue
    hr = r[13]
    m = RUBY.fullmatch(hr)
    if not m:
        continue
    # 2字の読みを字ごとに分けられないので、他の語のふりがなから1字の読みを推定する
    variants.setdefault(('__pair__', hyoki, m.group(2)), None)

# 1字の読み（辞典のふりがなから集める：漢字1字の塊とその読み）
char_read = collections.defaultdict(set)
for r in words:
    for m in RUBY.finditer(r[13]):
        if len(m.group(1)) == 1 and m.group(2):
            char_read[m.group(1)].add(m.group(2))
pair_variants = {}
for key, _ in list(variants.items()):
    if isinstance(key, tuple):
        _, hy, yo = key
        a, b = hy
        for ra in char_read.get(a, ()):
            if yo.startswith(ra) and len(yo) > len(ra):
                pair_variants[ra + b] = hy          # 時こく（じ＋刻）… 前をかな
                pair_variants[a + yo[len(ra):]] = hy  # 時こく（時＋こく）… 後ろをかな
        del variants[key]
variants.update({k: v for k, v in pair_variants.items() if k != v and KANJI.search(k) and len(k) >= 3})

# 変種のうち、それ自体が辞典の見出し語（かな＋漢字で正しい語）なら除く
headset = set(r[1] for r in words)
def _kana_part_len(v):
    return len(re.sub(r'[一-鿿々]', '', v))
variants = {k: v for k, v in variants.items() if k not in headset and k not in SAFE_SKIP and _kana_part_len(k) >= 2}
variants.update(MANUAL)

# 執筆結果を読む（あとのファイルが勝つ）
idmap = json.loads((WORK / 'id_map.json').read_text(encoding='utf-8')) if (WORK / 'id_map.json').exists() else {}
last = {}
for f in sorted((WORK / 'entries').glob('*.jsonl')):
    if f.name == 'zz_mazegaki.jsonl':
        continue
    for line in f.read_text(encoding='utf-8').splitlines():
        if line.strip():
            e = json.loads(line)
            e['id'] = idmap.get(e['id'], e['id'])
            last[e['id']] = e

found = collections.Counter()
examples = collections.defaultdict(list)
fixed = []
vkeys = sorted(variants, key=len, reverse=True)
for e in last.values():
    changed = False
    new = {'id': e['id'], 'hyoki': e['hyoki'], 'imi': list(e.get('imi', [])), 'reibun': list(e.get('reibun', [])), 'kanren': list(e.get('kanren', []))}
    for field in ('imi', 'reibun', 'kanren'):
        for i, s in enumerate(new[field]):
            t = s
            for v in vkeys:
                if v in t and e['hyoki'] != v:
                    # かなで始まる変種（かい物・たい気）は、直前がひらがなだと別の語の一部（やわらかい物・泣きたい気持ち）
                    if not KANJI.match(v[0]):
                        t2 = re.sub(r'(?<![ぁ-ゟ])' + re.escape(v), variants[v], t)
                    else:
                        t2 = t.replace(v, variants[v])
                    if t2 == t:
                        continue
                    t = t2
                    found[v] += 1
                    if len(examples[v]) < 3:
                        examples[v].append(f"{e['hyoki']}: {s[:30]}")
            if t != s:
                new[field][i] = t
                changed = True
    if changed:
        fixed.append(new)

print(f'変種の数 {len(variants)}／見つかった語 {len(fixed)}／置きかえ {sum(found.values())} 箇所')
for v, n in found.most_common(40):
    print(f'  {v} → {variants[v]}  ×{n}   例: {examples[v][0] if examples[v] else ""}')
if FIX:
    out = WORK / 'entries' / 'zz_mazegaki.jsonl'
    out.write_text(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in fixed), encoding='utf-8')
    print('wrote', out.relative_to(ROOT), len(fixed))
