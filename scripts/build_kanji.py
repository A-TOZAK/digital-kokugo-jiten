#!/usr/bin/env python3
"""付録「学年別漢字表」と、辞典の漢字カードのデータを組む → data/kanji.js

入力（work/sources/）
  mext_onkun.json   文科省「音訓の小・中・高等学校段階別割り振り表」を scripts/parse_mext_onkun.py で読んだもの（常用漢字2136字）
  kanjidic_sub.json KANJIDIC2 から画数・部首番号（小学校の1026字ぶん）と、訓読みの送りがなの切れ目
  fuhyo.json        付表（熟字訓など）の小・中・高の割り振り
入力（data/）
  words.js          辞典の言葉。読みごとに「その読みを使う言葉」を集めるのに使う（scripts/build_data.py が先）

出力
  data/kanji.js     window.KOKUGO_KANJI = {
                      grades:{1:[...],...},
                      kanji:{"鳥":{g,s,rad,radName,on:[],kun:[],onHi:[],kunHi:[],tk:[],ex:{読み:[語id,...]},exn:{読み:語数}}},
                      chu:{"汁":{on:[],kun:[],onHi:[],kunHi:[],ex,exn}},   … 小学校で習わない常用漢字（中学校で習う）
                      tokubetsu:[...] }
  on/kun     … 小学校で習う読み（音は片仮名、訓は平仮名）。chu では中学校で習う読み
  onHi/kunHi … 中学校・高等学校で習う読み。chu では高等学校で習う読み
  ex/exn     … 読みごとに、その読みでその漢字を使っている辞典の言葉（多くて8語）と、その数
"""
import collections
import json
import pathlib
import re

from radicals import RADICALS

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'work' / 'sources'
onkun = json.load(open(SRC / 'mext_onkun.json', encoding='utf-8'))
kd = json.load(open(SRC / 'kanjidic_sub.json', encoding='utf-8'))
fuhyo = json.load(open(SRC / 'fuhyo.json', encoding='utf-8'))
W = open(ROOT / 'data' / 'words.js', encoding='utf-8').read()
WORDS = json.loads(W[W.index('=') + 1:W.rindex(';')])['words']

KATA = re.compile(r'^[ァ-ヶー]+$')


def hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


out = {'grades': {str(g): [] for g in range(1, 7)}, 'kanji': {}, 'chu': {}, 'tokubetsu': []}
for k, e in onkun.items():
    g = e['grade']
    on, kun, onHi, kunHi = [], [], [], []
    low = '小' if g else '中'   # 小学校の字は「小」が主、ほかの常用漢字は「中」が主
    for r in e['readings']:
        rd = r['r']
        is_on = bool(KATA.match(rd))
        if r['stage'] == low:
            (on if is_on else kun).append(rd)
        else:
            (onHi if is_on else kunHi).append(rd)
    if g:
        info = kd.get(k, {})
        radc, radname = RADICALS.get(info.get('rad'), ('', ''))
        out['grades'][str(g)].append(k)
        out['kanji'][k] = {'g': g, 's': info.get('strokes'), 'rad': radc, 'radName': radname,
                           'on': on, 'kun': kun, 'onHi': onHi, 'kunHi': kunHi}
    else:
        out['chu'][k] = {'on': on, 'kun': kun, 'onHi': onHi, 'kunHi': kunHi}

for f in fuhyo:
    if f.get('stage') == '小':
        out['tokubetsu'].append({'w': f['word'], 'r': f['reading'], 'v': f.get('variants', [])})
        for ch in f['word']:
            if ch in out['kanji']:
                out['kanji'][ch].setdefault('tk', []).append({'w': f['word'], 'r': f['reading']})

# ===== 読みごとに「その読みを使う言葉」を集める =====
# 言葉のふりがな（漢字{よみ}）を、漢字1字ずつの読みに分ける。分け方が1通りに決まる字だけ数える
DAKU = dict(zip('かきくけこさしすせそたちつてとはひふへほ', 'がぎぐげござじずぜぞだぢづでどばびぶべぼ'))
HAN = dict(zip('はひふへほ', 'ぱぴぷぺぽ'))


def variants(base, is_on):
    """読み base（平仮名）が言葉の中で変わった形：連濁（がみ）・半濁（ぱつ）・促音（がっ）"""
    forms = {base}
    if base[0] in DAKU:
        forms.add(DAKU[base[0]] + base[1:])
    if base[0] in HAN:
        forms.add(HAN[base[0]] + base[1:])
    if is_on and len(base) >= 2 and base[-1] in 'つくちき':
        forms |= {f[:-1] + 'っ' for f in list(forms)}
    return forms


def forms_of(k):
    """漢字 k の {言葉の中での形: もとの読み}。訓は送りがなを落とした形（おこな.う → おこな）も"""
    e = out['kanji'].get(k) or out['chu'].get(k)
    if not e:
        return None
    m = collections.defaultdict(set)
    for rd in e['on'] + e['onHi']:
        for f in variants(hira(rd), True):
            m[f].add(rd)
    for rd in e['kun'] + e['kunHi']:
        stems = {rd}
        for d in kd.get(k, {}).get('kun', []):
            d = d.replace('-', '')
            if '.' in d and d.replace('.', '') == rd:
                stems.add(d.split('.')[0])
        for s in stems:
            for f in variants(s, False):
                m[f].add(rd)
    return m


FORMS = {}


def segment(run, yomi):
    """漢字の並び run を読み yomi に当てる分け方をすべて出す（々は前の字と同じ読み）"""
    res = []

    def go(i, pos, acc):
        if len(res) > 20:
            return
        if i == len(run):
            if pos == len(yomi):
                res.append(list(acc))
            return
        ch = run[i]
        if ch == '々':
            if not acc:
                return
            prev = acc[-1]
            cand = {f: {prev[1]} for f in variants(prev[2], False)}
            key = prev[0]
        else:
            if ch not in FORMS:
                FORMS[ch] = forms_of(ch)
            cand = FORMS[ch]
            key = ch
            if cand is None:
                return
        for f, bases in cand.items():
            if yomi.startswith(f, pos):
                for b in bases:
                    acc.append((key, b, f))
                    go(i + 1, pos + len(f), acc)
                    acc.pop()
    go(0, 0, [])
    return res


uses = collections.defaultdict(lambda: collections.defaultdict(list))
for w in WORDS:
    wid, hyoki, grade, ruby = w[0], w[1], w[5], w[13]
    for run, yomi in re.findall(r'([一-鿿々〆𠀀-𯿿]+)\{([^}]*)\}', ruby):
        segs = segment(run, yomi)
        if not segs:
            continue
        for i, ch in enumerate(run):
            if ch == '々':
                continue
            got = {s[i][1] for s in segs}
            if len(got) == 1:
                rd = got.pop()
                if wid not in uses[ch][rd]:
                    uses[ch][rd].append(wid)

order = {w[0]: (len(w[1]) > 4, w[5], len(w[1]), w[3]) for w in WORDS}
for ch, by in uses.items():
    e = out['kanji'].get(ch) or out['chu'].get(ch)
    if not e:
        continue
    e['ex'] = {rd: sorted(ids, key=lambda i: order[i])[:8] for rd, ids in by.items()}
    e['exn'] = {rd: len(ids) for rd, ids in by.items()}

# 検算
for g in range(1, 7):
    print(g, len(out['grades'][str(g)]))
assert sum(len(v) for v in out['grades'].values()) == 1026
assert len(out['chu']) == 2136 - 1026
print('画数なし', [k for k, v in out['kanji'].items() if not v['s']])
print('小学校の読みなし', [k for k, v in out['kanji'].items() if not v['on'] and not v['kun']])
print('特別な読み方', len(out['tokubetsu']))
nread = sum(len(v['on']) + len(v['kun']) for v in out['kanji'].values())
nex = sum(1 for v in out['kanji'].values() for rd in v['on'] + v['kun'] if v.get('ex', {}).get(rd))
print(f'小学校の読み {nread}・そのうち言葉の例がある読み {nex}')

DATA = ROOT / 'data'
js = 'window.KOKUGO_KANJI = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n'
(DATA / 'kanji.js').write_text(js, encoding='utf-8')
print('wrote', DATA / 'kanji.js', len(js), 'bytes')
