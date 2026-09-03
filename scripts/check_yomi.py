#!/usr/bin/env python3
"""見出し語の読み（yomi）を形態素解析（fugashi + unidic-lite）の読みと突き合わせて、食いちがう語を出す。

読みの誤りは辞典の致命傷（例：運動場を「うんどうば」）。機械の読みも完全ではないので、
出てきた語は人が見て判断する。漢字を含む見出しだけを見る（かなの見出しは読み＝表記）。

使い方: python3 scripts/check_yomi.py            # 一覧を出す
        python3 scripts/check_yomi.py --tsv > work/yomi_diff.tsv
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    from fugashi import Tagger
except ImportError:
    print('fugashi が要ります: pip install fugashi unidic-lite', file=sys.stderr)
    sys.exit(1)

tagger = Tagger()
KATA = re.compile(r'[ァ-ヶー]')


def to_hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def machine_yomi(surface):
    out = []
    for tok in tagger(surface):
        f = tok.feature
        kana = getattr(f, 'kana', None) or getattr(f, 'pron', None)
        if kana and kana != '*':
            out.append(kana)
        else:
            out.append(tok.surface)
    return to_hira(''.join(out))


def norm(s):
    # 長音・小書きの差はゆるく見る（「ぢ／じ」「づ／ず」も同一視）
    s = to_hira(s).replace('ー', '')
    return s.replace('ぢ', 'じ').replace('づ', 'ず').replace('を', 'お')


head = json.load(open(ROOT / 'work' / 'headwords.json', encoding='utf-8'))['words']
rows = []
for h in head:
    hy = h['hyoki']
    if not re.search(r'[一-鿿々]', hy):
        continue
    my = machine_yomi(hy)
    if norm(my) != norm(h['yomi']):
        rows.append((h['id'], hy, h['yomi'], my))

tsv = '--tsv' in sys.argv
if tsv:
    print('id\thyoki\tyomi\tmachine')
    for r in rows:
        print('\t'.join(r))
else:
    print(f'漢字を含む見出しのうち、機械の読みと食いちがう語: {len(rows)}')
    for r in rows[:60]:
        print('  ', r[1], '｜辞典', r[2], '｜機械', r[3], f'（{r[0]}）')
    if len(rows) > 60:
        print(f'   … ほか {len(rows) - 60} 語（--tsv で全部）')
