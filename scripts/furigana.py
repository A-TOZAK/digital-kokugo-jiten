#!/usr/bin/env python3
"""ふりがなを付ける道具。

    from furigana import add_ruby
    add_ruby("学校の北には公園がある。")  -> "学校{がっこう}の北{きた}には公園{こうえん}がある。"

記法：漢字の並びの直後に {よみ} を付ける。送りがなは外に出す（走{はし}る）。画面側（app.js）が {…} を <ruby> に展開する。

読みの取り方
  1. Sudachi（sudachipy + sudachidict_core・分割モードC）を主に使う。無ければ fugashi（unidic-lite）
  2. 両方あるときは fugashi でも読んで、食い違った漢字の並びを CONFLICTS に積む（あとで人が見る）
  3. 子どもの辞典として決めている読み（今日→きょう、明日→あした など）で上書きする
  4. 「毎日本」のように切り方をまちがえやすい並びは、切り方を直す
"""
import re

KANJI = r'[一-鿿々〆]'
KANJI_RUN = re.compile(f'{KANJI}+')
HAS_KANJI = re.compile(KANJI)

try:
    from sudachipy import Dictionary, SplitMode
    _sudachi = Dictionary().create()
    _MODE = SplitMode.C
except Exception:  # sudachipy が無い
    _sudachi = None
try:
    from fugashi import Tagger
    _fugashi = Tagger()
except Exception:
    _fugashi = None

if _sudachi is None and _fugashi is None:
    raise SystemExit('sudachipy か fugashi のどちらかが要ります（pip install sudachipy sudachidict_core）')

# 子どもの辞典として決めている読み（表記が完全に一致したときだけ）
PREFER = {
    '今日': 'きょう', '明日': 'あした', '昨日': 'きのう', '今年': 'ことし', '今朝': 'けさ', '大人': 'おとな',
    '一人': 'ひとり', '二人': 'ふたり', '日本': 'にほん', '日本語': 'にほんご', '日本人': 'にほんじん', '上手': 'じょうず',
    '下手': 'へた', '一日': 'いちにち', '二日': 'ふつか', '一つ': 'ひとつ', '二つ': 'ふたつ', '三つ': 'みっつ', '四つ': 'よっつ',
    '五つ': 'いつつ', '六つ': 'むっつ', '七つ': 'ななつ', '八つ': 'やっつ', '九つ': 'ここのつ', '十': 'じゅう', '何': 'なに',
    '今': 'いま', '人々': 'ひとびと', '日々': 'ひび', '時々': 'ときどき', '家': 'いえ', '後': 'あと', '間': 'あいだ',
    '中': 'なか', '前': 'まえ', '方': 'ほう', '一年生': 'いちねんせい', '二年生': 'にねんせい', '三年生': 'さんねんせい',
    '四年生': 'よねんせい', '五年生': 'ごねんせい', '六年生': 'ろくねんせい', '母': 'はは', '父': 'ちち', '兄': 'あに',
    '姉': 'あね', '弟': 'おとうと', '妹': 'いもうと', '友達': 'ともだち', '先生': 'せんせい', '一日中': 'いちにちじゅう',
    '者': 'もの',   # 単独の「者」（あらくれ者・若い者）
    # 2026-09-04 追加。解析器が単独の漢字を音読みにしてしまうところ（木の実→み、種をまく→たね）。
    # 「実に・実は・名を捨てて実を取る」の 実 は じつ なので、そこは手書きのルビで守っている。
    # 「色」は入れない（三原色の「二色」が にしょく なので、いろ に固定すると逆に壊れる）。
    # 「花びん・花だん」は かびん・かだん が正しいので直さない。
    '実': 'み', '種': 'たね', '草': 'くさ', '階': 'かい',   # 階 は解析器が古語の「きざはし」にすることがある
    '三角形': 'さんかくけい', '四角形': 'しかくけい', '五角形': 'ごかくけい', '六角形': 'ろっかくけい',
}
# 切り方を直す（表面の並び → 正しい切り方と読み）
RESPLIT = {
    ('毎', '日本'): [('毎日', 'まいにち'), ('本', 'ほん')],
    ('今', '日本'): [('今日', 'きょう'), ('本', 'ほん')],
    ('昨', '日本'): [('昨日', 'きのう'), ('本', 'ほん')],
    ('明', '日本'): [('明日', 'あした'), ('本', 'ほん')],
    ('休', '日本'): [('休日', 'きゅうじつ'), ('本', 'ほん')],
    ('淮南', '子'): [('淮南子', 'えなんじ')],          # 故事成語の由来（書名）
    ('音', '沙汰'): [('音', 'おと'), ('沙汰', 'さた')],   # 音沙汰
    ('二', '本'): [('二本', 'にほん')], ('三', '本'): [('三本', 'さんぼん')], ('四', '本'): [('四本', 'よんほん')],
    ('一', '本'): [('一本', 'いっぽん')], ('六', '本'): [('六本', 'ろっぽん')], ('八', '本'): [('八本', 'はっぽん')], ('十', '本'): [('十本', 'じゅっぽん')],
    ('四', '人'): [('四人', 'よにん')], ('七', '人'): [('七人', 'しちにん')], ('四', '日'): [('四日', 'よっか')], ('四', '年'): [('四年', 'よねん')],
    # 算数の図形。四+角形 に割れて「よんかくけい」になるのを直す（2026-09-04）
    ('三', '角形'): [('三角形', 'さんかくけい')], ('四', '角形'): [('四角形', 'しかくけい')],
    ('五', '角形'): [('五角形', 'ごかくけい')], ('六', '角形'): [('六角形', 'ろっかくけい')],
    ('多', '角形'): [('多角形', 'たかくけい')],
}

CONFLICTS = []   # (surface, sudachi, fugashi, text)


def kata_to_hira(s: str) -> str:
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def _tokens_sudachi(text):
    out = []
    for m in _sudachi.tokenize(text, _MODE):
        out.append((m.surface(), kata_to_hira(m.reading_form() or '')))
    return out


def _tokens_fugashi(text):
    out = []
    for w in _fugashi(text):
        kana = getattr(w.feature, 'kana', None) or ''
        out.append((w.surface, kata_to_hira(kana) if kana != '*' else ''))
    return out


def _apply_resplit(tokens):
    out = []
    i = 0
    while i < len(tokens):
        if i + 1 < len(tokens) and (tokens[i][0], tokens[i + 1][0]) in RESPLIT:
            out.extend(RESPLIT[(tokens[i][0], tokens[i + 1][0])])
            i += 2
            continue
        out.append(tokens[i])
        i += 1
    return out


def _align(surface: str, reading: str):
    """surface（漢字かな交じり）と reading（ひらがな）を突き合わせ、漢字の並びごとに {よみ} を付ける。合わなければ None。"""
    parts = re.split(f'({KANJI}+)', surface)
    pattern = ''
    for p in parts:
        if not p:
            continue
        pattern += '(.+?)' if KANJI_RUN.fullmatch(p) else re.escape(kata_to_hira(p))
    m = re.fullmatch(pattern, reading)
    if not m:
        return None
    groups = list(m.groups())
    out = ''
    gi = 0
    for p in parts:
        if not p:
            continue
        if KANJI_RUN.fullmatch(p):
            out += f'{p}{{{groups[gi]}}}'
            gi += 1
        else:
            out += p
    return out


def _ruby_plain(text: str) -> str:
    if _sudachi is not None:
        toks = _apply_resplit(_tokens_sudachi(text))
        other = _apply_resplit(_tokens_fugashi(text)) if _fugashi is not None else None
    else:
        toks = _apply_resplit(_tokens_fugashi(text))
        other = None
    # 食い違いの記録（同じ表面の漢字語で読みが違うもの）
    if other is not None:
        a = {s: r for s, r in toks if HAS_KANJI.search(s)}
        b = {s: r for s, r in other if HAS_KANJI.search(s)}
        for s, r in a.items():
            if s in b and b[s] and r and b[s] != r and s not in PREFER:
                CONFLICTS.append((s, r, b[s], text))
    out = []
    prev = ''
    for s, kana in toks:
        if not HAS_KANJI.search(s):
            out.append(s); prev = s
            continue
        hira = PREFER.get(s, kana)
        # 「食べ方・読み方」の 方 は かた（解析器が かた と言うときは信じる。「うしろの方」は ほう のまま）
        if s == '方' and kana == 'かた' and prev != 'の':
            hira = 'かた'
        prev = s
        if not hira:
            out.append(f'{s}{{}}')
            continue
        aligned = _align(s, hira)
        out.append(aligned if aligned else f'{s}{{{hira}}}')
    return ''.join(out)


def add_ruby(text: str) -> str:
    """テキスト全体にふりがな記法を付ける。すでに {…} が付いている箇所はそのまま。"""
    if not HAS_KANJI.search(text):
        return text
    chunks = re.split(r'([一-鿿々〆]+\{[^}]*\})', text)
    out = []
    for ch in chunks:
        if re.fullmatch(r'[一-鿿々〆]+\{[^}]*\}', ch):
            out.append(ch)
        else:
            out.append(_ruby_plain(ch))
    return ''.join(out)


def reading_of(text: str) -> str:
    """語や短い文のよみ（ひらがな）を返す。関連語の照合に使う。"""
    if not HAS_KANJI.search(text):
        return kata_to_hira(text)
    toks = _apply_resplit(_tokens_sudachi(text)) if _sudachi is not None else _apply_resplit(_tokens_fugashi(text))
    return ''.join(PREFER.get(s, r) if HAS_KANJI.search(s) else kata_to_hira(s) for s, r in toks)


def strip_ruby(text: str) -> str:
    return re.sub(r'\{[^}]*\}', '', text)


if __name__ == '__main__':
    import sys
    for line in (sys.argv[1:] or ['休みの間、毎日本を読んだ。', '今日は日本語の勉強をした。', '昨日、今日、明日。', '走る犬が見えた。']):
        print(add_ruby(line))
    if CONFLICTS:
        print('食い違い', CONFLICTS)
