#!/usr/bin/env python3
"""ふりがなを付ける道具（fugashi + unidic-lite）。

    from furigana import add_ruby
    add_ruby("学校の北には公園がある。")  -> "学校{がっこう}の北{きた}には公園{こうえん}がある。"

記法：漢字の並びの直後に {よみ} を付ける。送りがなは外に出す（走{はし}る）。
画面側（app.js）が {…} を <ruby> に展開する。
読みは UniDic の kana（表記どおりの仮名。キョー ではなく キョウ）を使う。
"""
import re
from fugashi import Tagger

_tagger = Tagger()
KANJI = r'[一-鿿々〆]'
KANJI_RUN = re.compile(f'{KANJI}+')
HAS_KANJI = re.compile(KANJI)


def kata_to_hira(s: str) -> str:
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def _align(surface: str, reading: str):
    """surface（漢字かな交じり）と reading（ひらがな）を突き合わせ、
    漢字の並びごとに {よみ} を付けた文字列を返す。合わなければ None。"""
    parts = re.split(f'({KANJI}+)', surface)  # 漢字の並びと、かなの並びを交互に
    pattern = ''
    for p in parts:
        if not p:
            continue
        if KANJI_RUN.fullmatch(p):
            pattern += '(.+?)'
        else:
            pattern += re.escape(kata_to_hira(p))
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


def add_ruby(text: str) -> str:
    """テキスト全体にふりがな記法を付ける。すでに {…} が付いている箇所はそのまま。"""
    if not HAS_KANJI.search(text):
        return text
    # すでに付いているルビは壊さない
    chunks = re.split(r'([一-鿿々〆]+\{[^}]*\})', text)
    out = []
    for ch in chunks:
        if re.fullmatch(r'[一-鿿々〆]+\{[^}]*\}', ch):
            out.append(ch)
        else:
            out.append(_ruby_plain(ch))
    return ''.join(out)


def _ruby_plain(text: str) -> str:
    out = []
    for w in _tagger(text):
        s = w.surface
        if not HAS_KANJI.search(s):
            out.append(s)
            continue
        kana = getattr(w.feature, 'kana', None) or ''
        if not kana or kana == '*':
            out.append(f'{s}{{}}')  # 読みが取れない：空ルビで印を残す（検査で拾う）
            continue
        hira = kata_to_hira(kana)
        aligned = _align(s, hira)
        out.append(aligned if aligned else f'{s}{{{hira}}}')
    return ''.join(out)


def strip_ruby(text: str) -> str:
    return re.sub(r'\{[^}]*\}', '', text)


if __name__ == '__main__':
    import sys
    for line in (sys.argv[1:] or ['学校の北には公園があり、走る犬が見えた。今日は暑い日だった。お茶を飲む。歌い手。']):
        print(add_ruby(line))
