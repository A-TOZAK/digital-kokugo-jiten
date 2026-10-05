#!/usr/bin/env python3
"""文科省「音訓の小・中・高等学校段階別割り振り表」（平成29年3月）の PDF を、文字の座標から読み直す → work/sources/mext_onkun.json

入力  work/sources/mext_onkun.pdf（文科省の PDF そのもの。pdftotext -bbox で文字と座標を取り出す）
出力  work/sources/mext_onkun.json
        { "鳥": {"kanji": "鳥", "grade": 2, "readings": [{"r": "チョウ", "stage": "小", "special": false}, ...]}, ... }
        常用漢字 2136字すべて。grade は学年別漢字配当表の学年（表の漢字の右の数字）。小学校で習わない字は null
        stage は ○ の欄（小・中・高）。special は「1字下げ」＝特別なもの・用法のごく狭いもの
      work/sources/fuhyo.json
        付表1（熟字訓など）と付表2（都道府県名）。[{"word", "reading", "stage", "variants"}]

読み方
  1ページに表が3列。列の見出し「漢」「小学校」「中学校」「高等学校」の x 座標で列と ○ の欄を決める。
  同じ高さ（y）に並ぶ語を1行とし、漢字の欄に字があれば新しい字、なければ前の字の続きの読み。
  列やページをまたいで読みが続くことがあるので、「いまの字」はページをまたいで持ち越す。

手で直すところ（2026-10-05・PDF を画像にして目で確かめた）
  𠮟（しかる）だけは PDF の中で字が画像になっていて文字として取り出せない。そのままだと、
  𠮟の読み「シツ」「しかる」が一つ前の「七」にくっつく。七の読みのあとに来る2つを𠮟へ移す。
  前の版の data/kanji.js は、この取り違えで七に「シツ・しかる」が出ていた。

検算
  字数 2136・学年ごとの字数（80・160・200・202・193・191）。教育漢字の読みは KANJIDIC2 の読みにあるか
  （KANJIDIC2 にない読みは常用漢字表で確かめた KNOWN だけ通す）。
"""
import collections
import html
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'work' / 'sources'
PDF = SRC / 'mext_onkun.pdf'

W = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
KANJI = re.compile(r'^[㐀-䶿一-鿿豈-﫿\U00020000-\U0002ffff]$')
KANA = re.compile(r'^[ぁ-ゖァ-ヶー]+$')
GRADE_COUNT = {1: 80, 2: 160, 3: 200, 4: 202, 5: 193, 6: 191}
# KANJIDIC2 に載っていないが、常用漢字表（平成22年）にある読み（2026-10-05 確かめた）
KNOWN = {('速', 'はやまる'), ('中', 'ジュウ'), ('務', 'つとまる')}


def words_of(page):
    return [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in W.findall(page)]


def parse_main(pages):
    out = collections.OrderedDict()
    cur = None
    for pg in pages:
        ws = words_of(pg)
        if any(w[4].startswith('付表') for w in ws):
            break
        heads = sorted([w for w in ws if w[4] == '漢' and w[1] < 100], key=lambda w: w[0])
        if not heads:
            continue
        sho = sorted([w for w in ws if w[4] == '小学校'], key=lambda w: w[0])
        chu = sorted([w for w in ws if w[4] == '中学校'], key=lambda w: w[0])
        ko = sorted([w for w in ws if w[4] == '高等学校'], key=lambda w: w[0])
        starts = [h[0] for h in heads] + [9999]
        for ci in range(len(heads)):
            x0, x1 = starts[ci] - 5, starts[ci + 1] - 5
            stage_x = {'小': (sho[ci][0] + sho[ci][2]) / 2, '中': (chu[ci][0] + chu[ci][2]) / 2, '高': (ko[ci][0] + ko[ci][2]) / 2}
            rows = collections.defaultdict(list)
            for w in ws:
                if x0 <= w[0] < x1 and w[1] > 98:
                    rows[round(w[1])].append(w)
            for y in sorted(rows):
                r = sorted(rows[y], key=lambda w: w[0])
                kan = [w for w in r if w[0] < starts[ci] + 10 and KANJI.match(w[4])]
                dig = [w for w in r if starts[ci] + 15 < w[0] < starts[ci] + 35 and re.match(r'^[1-6]$', w[4])]
                rd = [w for w in r if starts[ci] + 40 < w[0] < sho[ci][0] - 3 and KANA.match(w[4])]
                maru = [w for w in r if w[4] == '○']
                if kan:
                    cur = kan[0][4]
                    assert cur not in out, cur
                    out[cur] = {'kanji': cur, 'grade': int(dig[0][4]) if dig else None, 'readings': []}
                if not rd:
                    continue
                assert cur and len(maru) == 1, (cur, rd, maru)
                mx = (maru[0][0] + maru[0][2]) / 2
                stage = min(stage_x, key=lambda s: abs(stage_x[s] - mx))
                indent = rd[0][0] - (starts[ci] + 50.6)   # ふつうの読みは -0.7、1字下げは 5.6 前後
                out[cur]['readings'].append({'r': ''.join(w[4] for w in rd), 'stage': stage, 'special': indent > 3})
    # 𠮟：七のあとの「シツ」「しかる」を移す
    shichi = out['七']['readings']
    assert [x['r'] for x in shichi] == ['シチ', 'なな', 'ななつ', 'なの', 'シツ', 'しかる'], shichi
    moved = shichi[4:]
    del shichi[4:]
    items = list(out.items())
    i = [k for k, _ in items].index('七')
    items.insert(i + 1, ('𠮟', {'kanji': '𠮟', 'grade': None, 'readings': moved}))
    return collections.OrderedDict(items)


def parse_fuhyo(pages):
    """付表1・付表2。列の見出し「漢」ごとに、語・読み・○の欄を拾う。○のない行は前の語の別の書き方（海士・伯父など）"""
    items = []
    fpages = [pg for pg in pages if any(w[4].startswith('付表') for w in words_of(pg))]
    for pg in fpages:
        ws = words_of(pg)
        heads = sorted([w for w in ws if w[4] == '漢'], key=lambda w: (w[1], w[0]))
        sho = [w for w in ws if w[4] == '小学校']
        chu = [w for w in ws if w[4] == '中学校']
        ko = [w for w in ws if w[4] == '高等学校']
        fu2 = [w for w in ws if w[4].startswith('付表２')]
        for h in heads:
            if not any(abs(w[1] - h[1]) < 12 for w in sho):
                continue   # 表の見出しでない「漢」
            part = '付表2' if fu2 and h[1] > fu2[0][1] else '付表1'
            nxt = [g[0] for g in heads if abs(g[1] - h[1]) < 3 and g[0] > h[0]]
            x1 = min(nxt) - 5 if nxt else 9999
            yhi = fu2[0][1] - 2 if (fu2 and part == '付表1' and h[0] > fu2[0][0] - 50) else 9999
            sx = {}
            for nm, L in (('小', sho), ('中', chu), ('高', ko)):
                c = sorted([w for w in L if h[0] - 12 <= w[0] < x1 and w[1] > h[1]], key=lambda w: w[1])
                sx[nm] = (c[0][0] + c[0][2]) / 2
            rows = collections.defaultdict(list)
            for w in ws:
                if h[0] - 12 <= w[0] < x1 and h[1] + 15 < w[1] < yhi:
                    rows[round(w[1])].append(w)
            for y in sorted(rows):
                r = sorted(rows[y], key=lambda w: w[0])
                word = [w for w in r if w[0] < h[0] + 40]
                yomi = [w for w in r if h[0] + 40 <= w[0] < sx['小'] - 12 and w[4] != '○']
                maru = [w for w in r if w[4] == '○']
                if not word:
                    continue
                if not maru:
                    if items:
                        items[-1].setdefault('variants', []).append(word[0][4])
                    continue
                mx = (maru[0][0] + maru[0][2]) / 2
                stage = min(sx, key=lambda k: abs(sx[k] - mx))
                reading = ''.join(w[4] for w in yomi)
                reading = re.sub(r'（.*$', '', reading)   # 師走「しわす（「しはす」とも言う。）」の注は落とす
                if not reading and word[0][4] == '師走':
                    reading = 'しわす'   # 注が長くて読みの欄からはみ出す（PDF で確かめた）
                items.append({'word': word[0][4], 'reading': reading, 'stage': stage, 'part': part})
    return items


def main():
    xml = subprocess.run(['pdftotext', '-bbox', str(PDF), '-'], capture_output=True, text=True, check=True).stdout
    pages = re.findall(r'<page [^>]*>(.*?)</page>', xml, re.S)
    main_tbl = parse_main(pages)
    fuhyo = parse_fuhyo(pages)

    # 検算
    assert len(main_tbl) == 2136, len(main_tbl)
    cnt = collections.Counter(v['grade'] for v in main_tbl.values() if v['grade'])
    assert dict(cnt) == GRADE_COUNT, cnt
    kd = json.load(open(SRC / 'kanjidic_sub.json', encoding='utf-8'))
    hira = lambda s: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)
    for k, v in main_tbl.items():
        if not v['grade']:
            continue
        have = {hira(r.replace('-', '')) for r in kd[k]['on']} | {r.replace('-', '').replace('.', '') for r in kd[k]['kun']}
        for x in v['readings']:
            assert hira(x['r']) in have or (k, x['r']) in KNOWN, (k, x['r'])
    assert all(f['reading'] for f in fuhyo), [f for f in fuhyo if not f['reading']]
    assert sum(1 for f in fuhyo if f['stage'] == '小') == 45, sum(1 for f in fuhyo if f['stage'] == '小')

    json.dump(main_tbl, open(SRC / 'mext_onkun.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(fuhyo, open(SRC / 'fuhyo.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('常用漢字', len(main_tbl), '学年', sorted(cnt.items()), '付表', len(fuhyo), '（小学校', sum(1 for f in fuhyo if f['stage'] == '小'), '）')


if __name__ == '__main__':
    main()
