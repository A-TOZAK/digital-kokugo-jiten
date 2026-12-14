#!/usr/bin/env python3
"""AIっぽい表現の機械検査。

    python3 scripts/check_ai.py work/entries/*.jsonl      # 執筆結果（JSONL）を見る
    python3 scripts/check_ai.py --text somefile.md         # ふつうのテキストを見る

見つかった件数だけを見て終わらせない。1件ずつ現物を見て直す（docs/AIっぽい表現の定義.md §G）。
"""
import json, re, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
HEAD = {}
_hw = HERE.parent / 'work' / 'headwords.json'
if _hw.exists():
    for _w in json.loads(_hw.read_text(encoding='utf-8'))['words']:
        HEAD[_w['id']] = _w
PATTERNS = []
for line in (HERE / 'ng_patterns.txt').read_text(encoding='utf-8').splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    code, pat, desc = line.split('\t')
    PATTERNS.append((code, re.compile(pat), desc))

# 意味の欄でだけ見る追加パターン（例文では自然な語もある）
IMI_ONLY = [
    ('D3', re.compile(r'のこと。$'), '「〜のこと。」で終える（多すぎないか数える）'),
]


def scan_text(text, headword=''):
    hits = []
    for code, rx, desc in PATTERNS:
        m = rx.search(text)
        if m:
            frag = m.group(0)
            # 見出し語そのもの（しっかり／状態／便利 など）は、その語の項目では許す
            if headword and (frag in headword or headword in frag):
                continue
            hits.append((code, frag, desc))
    return hits


def check_entry(e, headword=None):
    problems = []
    # 「〜だろう」「〜によって」のような言い方の見出しは、〜を外して見る。
    # 意味の中には「から」「だろう」が入ってよいので、循環定義（C1）は見ない（2026-12-14）
    pattern = bool(headword) and headword.startswith('〜')
    if pattern:
        headword = headword.lstrip('〜')
    imi = e.get('imi') or []
    rei = e.get('reibun') or []
    if not imi:
        problems.append(('E0', '', '意味がない'))
    if len(imi) != len(rei):
        problems.append(('E1', f'{len(imi)}:{len(rei)}', '意味と例文の数が違う'))
    if len(imi) > 3:
        problems.append(('E2', str(len(imi)), '意味が4つ以上'))
    for s in imi:
        for h in scan_text(s, headword or ''):
            problems.append(h)
        if len(s) > 60:
            problems.append(('E3', s[:20], f'意味が長い（{len(s)}字）'))
        if not s.endswith('。'):
            problems.append(('E4', s[-5:], '意味が「。」で終わらない'))
        if headword and not pattern and len(headword) >= 2 and headword in s:
            problems.append(('C1', headword, '意味の中に見出し語（循環定義の疑い）'))
    stem = ''
    pos = e.get('pos') or HEAD.get(e.get('id', ''), {}).get('pos', '')
    if headword:
        # 慣用句・ことわざは活用して使う（腹を割って話す）ので、最後の1字を落とした形で見る
        stem = headword[:-1] if pos.startswith(('動詞', '形容詞', '慣用句', 'ことわざ', '故事成語', '連語')) else headword
        if pos.startswith(('動詞', '連語', '慣用句', 'ことわざ', '故事成語')) and headword.endswith('する'):
            stem = headword[:-2]   # 首を長くする → 首を長くして待つ
    for s in rei:
        for h in scan_text(s, headword or ''):
            problems.append(h)
        plain = re.sub(r'\{[^}]*\}', '', s)
        if stem and len(stem) >= 2 and stem not in plain:
            problems.append(('E7', plain[:16], '例文に見出し語が入っていない'))
        n = len(plain)
        limit = 40 if pos in ('ことわざ', '故事成語') else 32   # 見出しが長いことわざは40字まで
        if n > limit:
            problems.append(('E5', s[:20], f'例文が長い（{n}字）'))
        if n < 6:
            problems.append(('E6', s, '例文が短い'))
    return problems


def main(argv):
    if not argv:
        print(__doc__); return 1
    if argv[0] == '--text':
        total = 0
        for f in argv[1:]:
            for i, line in enumerate(pathlib.Path(f).read_text(encoding='utf-8').splitlines(), 1):
                for code, frag, desc in scan_text(line):
                    total += 1
                    print(f'{f}:{i}: [{code}] {frag} — {desc}')
        print(f'合計 {total} 件')
        return 1 if total else 0
    total = 0
    counts = {}
    for f in argv:
        for line in pathlib.Path(f).read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError as ex:
                print(f'{f}: JSONが壊れている: {ex}: {line[:60]}')
                total += 1
                continue
            hw = e.get('hyoki') or HEAD.get(e.get('id', ''), {}).get('hyoki')
            for code, frag, desc in check_entry(e, hw):
                total += 1
                counts[code] = counts.get(code, 0) + 1
                print(f"{f}: {e.get('id')} {e.get('hyoki','')} [{code}] {frag} — {desc}")
    print(f'合計 {total} 件', dict(sorted(counts.items())))
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
