#!/usr/bin/env python3
"""付録「学年別漢字表」のデータを組む → data/kanji.js

入力（work/sources/）
  mext_onkun.json   文科省「音訓の小・中・高等学校段階別割り振り表」から起こした 1026字の音訓と段階
  kanjidic_sub.json KANJIDIC2 から画数・部首番号
  fuhyo.json        常用漢字表 付表（熟字訓）の小・中・高の割り振り

出力
  data/kanji.js     window.KOKUGO_KANJI = { grades:{1:[...],...}, kanji:{"一":{g,s,rad,radName,on:[],kun:[],onHi:[],kunHi:[]}}, tokubetsu:[...] }
  on/kun  … 小学校で習う読み（音は片仮名、訓は平仮名。送りがなは「・」で区切って持つ：おく・る）
  onHi/kunHi … 中学校・高等学校で習う読み（「中学校で習う読み方」として小さく出す）
"""
import json, pathlib, re, unicodedata
from radicals import RADICALS

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'work' / 'sources'
onkun = json.load(open(SRC / 'mext_onkun.json', encoding='utf-8'))
kd = json.load(open(SRC / 'kanjidic_sub.json', encoding='utf-8'))
fuhyo = json.load(open(SRC / 'fuhyo.json', encoding='utf-8'))

KATA = re.compile(r'^[ァ-ヶー]+$')


def split_okurigana(kanji, reading):
    """訓読みの送りがなを KANJIDIC の情報なしに推定する：MEXTの表は送りがなの区切りを持たないので
    読みの末尾で活用しそうな部分を切る…のは危ないので、ここでは切らずにそのまま持つ。
    画面では読み全体を平仮名で出す（例：おこなう）。"""
    return reading


out = {'grades': {str(g): [] for g in range(1, 7)}, 'kanji': {}, 'tokubetsu': []}
for k, e in onkun.items():
    g = e['grade']
    info = kd.get(k, {})
    radn = info.get('rad')
    radc, radname = RADICALS.get(radn, ('', ''))
    on, kun, onHi, kunHi = [], [], [], []
    for r in e['readings']:
        rd = r['r']
        is_on = bool(KATA.match(rd))
        if r['stage'] == '小':
            (on if is_on else kun).append(rd)
        else:
            (onHi if is_on else kunHi).append(rd)
    out['grades'][str(g)].append(k)
    out['kanji'][k] = {
        'g': g, 's': info.get('strokes'), 'rad': radc, 'radName': radname,
        'on': on, 'kun': kun, 'onHi': onHi, 'kunHi': kunHi,
    }
for f in fuhyo:
    if f.get('stage') == '小':
        out['tokubetsu'].append({'w': f['word'], 'r': f['reading'], 'v': f.get('variants', [])})
        for ch in f['word']:
            if ch in out['kanji']:
                out['kanji'][ch].setdefault('tk', []).append({'w': f['word'], 'r': f['reading']})

# 検算
for g in range(1, 7):
    n = len(out['grades'][str(g)])
    print(g, n)
assert sum(len(v) for v in out['grades'].values()) == 1026
missing_s = [k for k, v in out['kanji'].items() if not v['s']]
print('画数なし', missing_s)
no_on = [k for k, v in out['kanji'].items() if not v['on'] and not v['kun']]
print('小学校の読みなし', no_on)
print('特別な読み方', len(out['tokubetsu']))

DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)
js = 'window.KOKUGO_KANJI = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n'
(DATA / 'kanji.js').write_text(js, encoding='utf-8')
print('wrote', DATA / 'kanji.js', len(js), 'bytes')
