#!/usr/bin/env python3
"""見出し語リストを組む → work/headwords.json と work/batches/batch_NN.json

材料
  work/sources/kyoikukihongoi_2009A.csv, 2009B.csv … 国語研 教育基本語彙データベース（CC BY 4.0）
  work/sources/BCCWJ_frequencylist_suw_ver1_0.tsv    … BCCWJ 短単位語彙表（--bccwj のときだけ読む。短単位の区切りが合わず、希少語の判定には結局使わなかった）
  work/sources/kanji_by_grade_wiki.json               … 学年別漢字配当表（1026字）
  work/sources/fuhyo.json                             … 熟字訓（常用漢字表 付表）
  work/gakushu_yogo.tsv / work/tsuika.tsv             … 学習で使う言葉・今の学校生活の言葉（自作）
  work/todofuken.tsv                                  … 都道府県
  work/drop_words.txt                                 … 落とす語

選び方
  ・語彙配当が 1（小学校低学年）か 2（小学校高学年）の語
  ・助詞・助動詞・造語成分・接頭/接尾だけの語は落とす
  ・7種の語彙表に多く載る語（score>=4）か、学校向けの表（田中・池原・中央・児言研）に載る語
  ・今の書き言葉でほとんど使われない語（BCCWJ pmw < 0.3 で学校向けの表にもない）は落とす
見出しの形
  ・外来語は片仮名。表外字・表外音訓・熟字訓（小学校で習う付表の語を除く）・中学以上の常用漢字はかな見出し（漢字は「漢字では」に添える）
  ・和語の副詞・接続詞・連体詞・感動詞・代名詞・連語はかな見出し
学年（目安）
  ・田中（学年指定）・中央（A/B/C）・池原（1〜3年）・阪本（A/B）・児言研（小A/B）を重みつきで平均し、
    漢字の配当学年で少し補正してから、各語の上下限を守って1〜6年に振る。学習用語は学習指導要領の学年を優先
"""
import csv, json, re, pathlib, collections, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'work' / 'sources'
WORK = ROOT / 'work'

KAN = re.compile(r'[一-鿿々]')
ASCII = re.compile(r'[A-Za-z]')

wiki = json.load(open(SRC / 'kanji_by_grade_wiki.json', encoding='utf-8'))
KGRADE = {k: int(g) for g, ks in wiki.items() for k in ks}
FUHYO = json.load(open(SRC / 'fuhyo.json', encoding='utf-8'))
FUHYO_SHO = {f['word'] for f in FUHYO if f.get('stage') == '小'} | {v for f in FUHYO if f.get('stage') == '小' for v in f.get('variants', [])}


def kanji_grade(s):
    ks = KAN.findall(s)
    return max((KGRADE.get(k, 7) if k != '々' else 0 for k in ks), default=0)


def to_hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def to_kata(s):
    return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in s)


# ---------- 落とす語 ----------
DROP = set()
for line in (WORK / 'drop_words.txt').read_text(encoding='utf-8').splitlines():
    line = line.strip()
    if line and not line.startswith('#'):
        DROP.add(line)

# ---------- かなで見出しにする語 ----------
KANA_ANY = set('''こと もの ところ とき ため わけ ほう ほど まで くらい ぐらい など やつ ほか うち
ありがとう ありがたい ごめん ごめんなさい ちょうだい おいで いただく ください ごみ そう そういう そんな こんな あんな どんな
これ それ あれ どれ ここ そこ あそこ どこ こちら そちら あちら どちら こっち そっち あっち どっち こう ああ どう
なぜ なに なん いつ だれ どなた いつも いつか いつまでも なかなか さまざま ところどころ ほうぼう くちぐち たびたび
だんだん いろいろ もともと われわれ ぞくぞく じゅんじゅん さんざん らくらく いちいち めちゃめちゃ まっさかさま さかさま
あかあかと さむざむ はなばなしい かりゅうど なるほど せっかく すてき ほんの ふさわしい しつけ しわざ いとこ
おじさん おばさん おじいさん おばあさん かかし ほくろ ほととぎす もず つくし こま ございます あなた あんた わたし わたくし
ぼく おれ きみ おてて せいぜい むちゃ めちゃくちゃ おとなしい ばか ばかばかしい めんどうくさい いっぱい'''.split())
KANA_VERB = set('''ある いる なる する できる ない よい いい よる おる くださる いらっしゃる おっしゃる なさる いたす もらう くれる
あげる やる しまう おく みる くる いく ゆく つく まいる'''.split())
KANA_NOUN = set('''にんじん あさがお おなか とびうお おやつ おもちゃ'''.split())

GO_MAP = {'御飯': 'ご飯', '御馳走': 'ごちそう', '御免': 'ごめん', '御礼': 'お礼', '御土産': 'お土産', '御菓子': 'お菓子',
          '御正月': 'お正月', '御年玉': 'お年玉', '御茶': 'お茶', '御宮': 'お宮', '御寺': 'お寺', '御客': 'お客', '御金': 'お金',
          '御主人': 'ご主人', '御覧': 'ご覧', '御存じ': 'ご存じ', '御世話': 'お世話', '御辞儀': 'おじぎ', '御互い': 'お互い',
          '御昼': 'お昼', '御祭り': 'お祭り', '御手洗い': 'お手洗い', '御風呂': 'お風呂', '御兄さん': 'お兄さん',
          '御姉さん': 'お姉さん', '御父さん': 'お父さん', '御母さん': 'お母さん', '御爺さん': 'おじいさん',
          '御婆さん': 'おばあさん', '御嬢さん': 'お嬢さん', '御坊さん': 'お坊さん', '御巡りさん': 'おまわりさん',
          '御大事': 'お大事', '御気の毒': 'お気の毒', '御目出度う': 'おめでとう', '御握り': 'おにぎり', '御弁当': 'お弁当',
          '御店': 'お店', '御話': 'お話', '御返事': 'お返事', '御手伝い': 'お手伝い', '御使い': 'お使い', '御釣り': 'お釣り',
          '御見舞い': 'お見舞い', '御化け': 'お化け', '御祝い': 'お祝い', '御月様': 'お月様', '御日様': 'お日様',
          '御国': 'お国', '御宅': 'お宅', '御家': 'お家', '御供': 'お供', '御守り': 'お守り', '御姫様': 'お姫様',
          '御医者': 'お医者', '御天気': 'お天気', '御帰り': 'お帰り', '御休み': 'お休み', '御早う': 'おはよう',
          '御世辞': 'お世辞', '御祖父さん': 'おじいさん', '御祖母さん': 'おばあさん', '御手手': 'お手手', '御土産': 'お土産'}
RENAME = {'子供': '子ども', '係り': '係', '内所': 'ないしょ', '何気無い': 'なにげない', '不断': 'ふだん', '相子': 'あいこ', '丁度': 'ちょうど', '目白': 'めじろ', '目高': 'メダカ', 'かたかな': 'カタカナ', '遊場': '遊び場', 'ピーティーエー': 'PTA', '仕合わせ': '幸せ', '小父さん': 'おじさん', '小母さん': 'おばさん'}
KANA_POS = {'副詞', '接続詞', '連体詞', '感動詞', '代名詞', '連語'}


def fix_go(h):
    for a, b in GO_MAP.items():
        h = h.replace(a, b)
    return h


def norm_repeat(h):
    """同じ漢字が続く語を「々」に（人人→人々）。ただし「一一」「日日」など読みが割れるものは呼び出し側で判断"""
    return re.sub(r'^([一-鿿])\1', r'\1々', h)


def _variant(v):
    juku = ('〈' in v) or ('《' in v)
    vv = re.sub(r'[〈〉《》]', '', v)
    hyogai = '×' in vv
    onkun = '△' in vv
    vv = vv.replace('×', '').replace('△', '')
    return vv.strip(), hyogai, onkun, juku


BAD_VARIANT = {'言い分け', '言い分ける', '後れる', '省みる', '係る', '割く', '訪ねる', '手後れ', '解かす', '縄飛び', '放す', '放れる',
               '万才', '引き延ばす', '独り', '奮う', '棒高飛び', '辞める'}   # 学年は低いが、その読みでふつう使わない書き方


def clean_hyoki(h):
    """表記の変種（返る・帰る・△還る）から見出しに使う形を選ぶ。
    最初の変種が印なし・小学校で習う漢字だけならそれ。そうでなければ、印なし・小学校の漢字だけで書ける変種のうち
    配当学年がいちばん低いもの（ふつう使わない書き方は除く）。なければ最初の変種。"""
    h = re.sub(r'〔[^〕]*〕', '', h)
    variants = [v for v in h.split('・') if v.strip()]
    if not variants:
        return '', False, False, False
    first = _variant(variants[0])
    if not (first[1] or first[2]) and first[0] and kanji_grade(first[0]) <= 6 and (not first[3] or first[0] in FUHYO_SHO):
        return first
    best = None
    for v in variants[1:]:
        cand = _variant(v)
        vv, hyogai, onkun, juku = cand
        if vv in BAD_VARIANT:
            continue
        if not (hyogai or onkun or juku) and vv and kanji_grade(vv) <= 6:
            g = kanji_grade(vv)
            if best is None or g < best[0]:
                best = (g, cand)
    if best:
        return best[1]
    return first


def pos_label(p):
    if p in ('名', '名・代'): return '名詞'
    if p.startswith('名') and ('ス' in p or 'サ変' in p): return '名詞・する'
    if p in ('名・形動', '形動・名', '名・ス自・形動'): return '名詞・形容動詞'
    if p.startswith('名・副') or p.startswith('副・名'): return '名詞・副詞'
    if p.startswith('名'): return '名詞'
    if re.match(r'(五|上一|下一|カ変|サ変)', p) or p.startswith('ス'): return '動詞'
    if p == '形': return '形容詞'
    if p in ('形動', 'トタル', '形動・副'): return '形容動詞'
    if p.startswith('副'): return '副詞'
    if p == 'トス自': return '副詞'
    if p == '連体': return '連体詞'
    if p == '接': return '接続詞'
    if p == '感': return '感動詞'
    if p == '代': return '代名詞'
    if p == '連語': return '連語'
    return 'その他'


def grade_signals(r):
    sig = []; lo = 1; hi = 6
    m = {'①': 1, '②': 2, '③': 3, '④': 4, '⑤': 5, '⑥': 6}
    if r['田中'] in m:
        g = m[r['田中']]; sig.append((g, 2.0)); lo = max(lo, g - 1); hi = min(hi, g + 1)
    c = r['中央']
    if c == 'A': sig.append((1.5, 2.0)); hi = min(hi, 3)
    elif c == 'B': sig.append((3.5, 2.0)); lo = max(lo, 2); hi = min(hi, 5)
    elif c == 'C': sig.append((5.5, 2.0)); lo = max(lo, 4)
    i = r['池原']
    if i and i[0].isdigit():
        sig.append((int(i[0]), 1.5)); hi = min(hi, 3)
    for col in ('阪本', '新阪本'):
        v = r[col]
        if v == 'A1': sig.append((1.5, 1.0)); hi = min(hi, 4)
        elif v == 'A2': sig.append((2.5, 1.0)); hi = min(hi, 4)
        elif v == 'B1': sig.append((4.0, 1.0)); lo = max(lo, 3)
        elif v == 'B2': sig.append((5.0, 1.0)); lo = max(lo, 3)
        elif v == 'B3': sig.append((6.0, 1.0)); lo = max(lo, 3)
    j = r['児言研']
    if j == '小A': sig.append((3.5, 0.5))
    elif j == '小B': sig.append((4.5, 0.5))
    if lo > hi: lo, hi = min(lo, hi), max(lo, hi)
    if hi - lo < 1:
        lo = max(1, lo - 1); hi = min(6, hi + 1)
    return sig, lo, hi


def score(r):
    s = int(r['出現数'] or 0)
    if r['国語研'] == '◎': s += 1.5
    elif r['国語研'] == '○': s += 0.5
    if r['中央'] in ('A', 'B', 'C'): s += 1
    if r['児言研'].startswith('小'): s += 1
    if r['田中']: s += 0.5
    if r['池原']: s += 0.5
    return s


def in_school_list(r):
    return bool(r['児言研'].startswith('小') or r['中央'] in ('A', 'B', 'C') or r['田中'] or r['池原'])


THEMES = [
    ('kotogara', 'ことがら・関係', {'10', '11', '12', '13', '14', '15'}),
    ('jikan', '時間', {'16'}),
    ('basho', '場所・方向', {'17'}),
    ('katachi', '形', {'18'}),
    ('kazu', '数・量', {'19'}),
    ('hito', '人・家族・なかま', {'20', '21', '22', '23', '24', '25'}),
    ('shakai', '社会・仕事', {'26', '27', '36', '37', '38'}),
    ('kokoro', '心・気持ち', {'30'}),
    ('kotoba', '言葉・学び・芸術', {'31', '32'}),
    ('kurashi', 'くらし・行動', {'33', '34', '35'}),
    ('mono', '物・道具・機械', {'40', '41', '45', '46', '47'}),
    ('ie', '食べ物・服・家', {'42', '43', '44'}),
    ('shizen', '自然・天気', {'50', '51', '52'}),
    ('ikimono', '生き物', {'53', '54', '55'}),
    ('karada', '体・いのち', {'56', '57'}),
    ('sonota', 'つなぐ言葉・気持ちの声', set()),
]
MID2THEME = {m: t[0] for t in THEMES for m in t[2]}
THEME_LABEL = {t[0]: t[1] for t in THEMES}


def theme_of(code, pos):
    if code and len(code) >= 4 and code[1] == '.':
        if code[0] == '4':
            return 'sonota'
        return MID2THEME.get(code[2:4], 'kotogara')
    if pos in ('接続詞', '感動詞'):
        return 'sonota'
    return ''


# ---------- 五十音 ----------
VOWEL = {}
for row, v in [('あかさたなはまやらわがざだばぱぁゃ', 'あ'), ('いきしちにひみりぎじぢびぴぃ', 'い'),
               ('うくすつぬふむゆるぐずづぶぷぅゅっゔ', 'う'), ('えけせてねへめれげぜでべぺぇ', 'え'),
               ('おこそとのほもよろをごぞどぼぽぉょ', 'お')]:
    for ch in row:
        VOWEL[ch] = v
SEION = dict(zip('がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽぁぃぅぇぉゃゅょっゔ',
                 'かきくけこさしすせそたちつてとはひふへほはひふへほあいうえおやゆよつう'))
ROWS = [('あ', 'あいうえお'), ('か', 'かきくけこ'), ('さ', 'さしすせそ'), ('た', 'たちつてと'), ('な', 'なにぬねの'),
        ('は', 'はひふへほ'), ('ま', 'まみむめも'), ('や', 'やゆよ'), ('ら', 'らりるれろ'), ('わ', 'わをん')]


def sort_key(yomi):
    h = to_hira(yomi)
    out = ''
    for c in h:
        if c == 'ー':
            out += VOWEL.get(out[-1], '') if out else ''
        elif c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            out += c.lower()
        else:
            out += c
    return out


def row_of(yomi):
    h = sort_key(yomi)
    if not h:
        return ''
    c = SEION.get(h[0], h[0])
    for r, chars in ROWS:
        if c in chars:
            return r
    return ''


# ---------- BCCWJ（あれば） ----------
BCCWJ = SRC / 'BCCWJ_frequencylist_suw_ver1_0.tsv'
freq = {}
if BCCWJ.exists() and '--bccwj' in sys.argv:
    with open(BCCWJ, encoding='utf-8') as f:
        rd = csv.reader(f, delimiter='\t')
        header = next(rd)
        iL, il, ip, ipos = header.index('lForm'), header.index('lemma'), header.index('pmw'), header.index('pos')
        for row in rd:
            if row[ipos].startswith(('助詞', '助動詞', '記号', '補助記号', '空白')):
                continue
            freq.setdefault(row[iL], []).append((row[il], float(row[ip])))
    print('BCCWJ 読み込み', len(freq), '読み')


def pmw_of(yomi, forms):
    cands = freq.get(to_kata(yomi))
    if not cands:
        return None
    best = 0.0
    for lemma, p in cands:
        if lemma in forms:
            best = max(best, p)
    if best == 0.0:
        best = max(p for _, p in cands)
    return best


# ---------- 国語研DB ----------
rowsA = list(csv.DictReader(open(SRC / 'kyoikukihongoi_2009A.csv', encoding='utf-8-sig')))
rowsB = {r['通し番号']: r for r in csv.DictReader(open(SRC / 'kyoikukihongoi_2009B.csv', encoding='cp932', errors='replace'))}
DROP_POS = {'造', '格助', '係助', '副助', '接助', '間助', '終助', '助動', '接尾', '接頭', '接頭・接尾'}

cands = []
rare_dropped = []
for r in rowsA:
    if r['語彙配当'] not in ('1', '2'):
        continue
    if r['品詞'] in DROP_POS or not r['見出し']:
        continue
    yomi_raw = r['見出し']
    if len(yomi_raw) == 1 and not r['品詞'].startswith('名'):
        continue
    if not (score(r) >= 4 or in_school_list(r)):
        continue
    hy, hyogai, onkun, juku = clean_hyoki(r['表記'])
    if not hy:
        hy = yomi_raw
    hy = fix_go(hy)
    hy = RENAME.get(hy, hy)
    gosyu = r['語種']
    yomi = to_hira(yomi_raw)   # 外来語も読みはひらがなにそろえる（五十音順と検索のため。2026-09-04）
    yomi_disp = yomi_raw if gosyu == 'G' else yomi   # かなで見せるときの形（外来語はカタカナのまま）
    if RENAME.get(yomi, yomi) == to_hira(RENAME.get(yomi, yomi)):
        yomi = RENAME.get(yomi, yomi)   # 読みはひらがなのまま（かたかな→カタカナ は見出しだけ）
    # 落とす語
    if hy in DROP or yomi in DROP or yomi_raw in DROP or to_hira(yomi_raw) in DROP:
        continue
    # 現代の書き言葉でほぼ使われない語（学校向けの表にもない）
    forms = {hy} | {re.sub(r'[×△〈〉《》]', '', v) for v in r['表記'].split('・')} | {yomi_raw}
    p = pmw_of(yomi, forms) if freq else None
    if p is not None and p < 0.3 and not in_school_list(r):
        rare_dropped.append((hy, yomi, p)); continue
    pos = pos_label(r['品詞'])
    alt = ''
    display = hy
    kanji_ok = kanji_grade(hy) <= 6
    if gosyu == 'G' or ASCII.search(hy):
        display = RENAME.get(yomi_disp, yomi_disp)   # 外来語はカタカナ。ピーティーエー→PTA のような英字の言い換えは RENAME で
    elif hyogai or onkun:
        display = yomi_disp
    elif juku and hy not in FUHYO_SHO:
        display = yomi_disp; alt = hy if kanji_ok else ''
    elif not kanji_ok:
        display = yomi_disp; alt = hy
    elif to_hira(yomi) in KANA_ANY or (pos.startswith('名詞') and to_hira(yomi) in KANA_NOUN) or (pos in ('動詞', '形容詞', '連体詞') and to_hira(yomi) in KANA_VERB):
        display = to_hira(yomi); alt = hy if KAN.search(hy) else ''
    elif pos in KANA_POS and gosyu == 'W':
        display = to_hira(yomi); alt = hy if KAN.search(hy) else ''
    if KAN.search(display) and display == hy:
        display = norm_repeat(display)
    if alt:
        alt = norm_repeat(alt)
    if display in (yomi, yomi_disp):
        alt = alt if alt != display else ''
    kg = kanji_grade(display)
    sig, lo, hi = grade_signals(r)
    cont = sum(g * w for g, w in sig) / sum(w for g, w in sig) if sig else (2.0 if r['語彙配当'] == '1' else 5.0)
    if 0 < kg <= 6 and kg > cont:
        cont += 0.25 * (kg - cont)
    if int(r['出現数'] or 0) >= 6:
        cont -= 0.3
    if gosyu == 'K' and kg >= 5:
        cont += 0.2
    code = rowsB.get(r['通し番号'], {}).get('分類番号1', '')
    cands.append({
        'id': 'k' + r['通し番号'], 'hyoki': display, 'yomi': yomi, 'alt': alt, 'pos': pos, 'cont': cont,
        'lo': lo, 'hi': hi, 'kgrade': kg, 'gosyu': gosyu, 'theme': theme_of(code, pos), 'tags': [],
        'score': score(r), 'thinking': r['児言研'].startswith('小'), 'src': 'ninjal', 'pmw': p,
    })
print('希少語として落とした', len(rare_dropped), rare_dropped[:40])

# ---------- 別の漢字の形を見出しに足す（国語研は「返る・帰る」を1語にまとめている） ----------
SPLIT = [('かえる', '返る'), ('かえる', '帰る'), ('はやい', '速い'), ('なおす', '治す'), ('なおる', '治る'), ('のぼる', '登る'),
         ('まわり', '周り'), ('あたたかい', '暖かい'), ('あたたかい', '温かい'), ('あたたまる', '温まる'), ('あたためる', '温める'),
         ('はかる', '測る'), ('はかる', '量る'), ('とる', '撮る'), ('かく', '描く'), ('あける', '空ける'), ('あく', '空く'),
         ('あげる', '挙げる'), ('あらわす', '現す'), ('あらわれる', '現れる'), ('つくる', '造る'), ('きく', '効く'), ('かえる', '代える'),
         ('さす', '指す'), ('なく', '鳴く'), ('おさめる', '納める'), ('たてる', '建てる'), ('こえる', '超える'), ('まざる', '混ざる'),
         ('まぜる', '混ぜる'), ('わかれる', '分かれる'), ('とぶ', '跳ぶ'), ('はなす', '放す'), ('はなれる', '放れる'),
         ('おこる', '起こる'), ('おこす', '起こす'), ('つとめる', '努める'), ('あう', '会う'), ('あう', '合う'), ('たずねる', '訪ねる')]
_have = {(c['yomi'], c['hyoki']) for c in cands}
_by_yomi_k = {}
for c in cands:
    _by_yomi_k.setdefault(c['yomi'], c)
for yo, form in SPLIT:
    if (yo, form) in _have or kanji_grade(form) > 6:
        continue
    base = _by_yomi_k.get(yo)
    if not base:
        continue
    c = dict(base)
    c['id'] = f"{base['id']}_{form}"; c['hyoki'] = form; c['alt'] = ''; c['kgrade'] = kanji_grade(form); c['tags'] = []
    cands.append(c); _have.add((yo, form))

# ---------- 学年（順位で目標分布に、各語の上下限を守る） ----------
TARGET = [0.09, 0.15, 0.18, 0.19, 0.20, 0.19]
cands.sort(key=lambda c: c['cont'])
n = len(cands)
bounds = []
acc = 0
for pr in TARGET:
    acc += pr
    bounds.append(int(round(acc * n)))
for i, c in enumerate(cands):
    g = 1 + sum(1 for b in bounds if i >= b)
    c['grade'] = max(c['lo'], min(c['hi'], min(g, 6)))
target_n = [round(pr * n) for pr in TARGET]
for _ in range(4):
    for g in range(6, 1, -1):
        bucket = [c for c in cands if c['grade'] == g]
        over = len(bucket) - target_n[g - 1]
        if over > 0:
            movable = sorted([c for c in bucket if c['lo'] <= g - 1], key=lambda c: c['cont'])
            for c in movable[:over]:
                c['grade'] = g - 1
    for g in range(1, 6):
        bucket = [c for c in cands if c['grade'] == g]
        over = len(bucket) - target_n[g - 1]
        if over > 0:
            movable = sorted([c for c in bucket if c['hi'] >= g + 1], key=lambda c: -c['cont'])
            for c in movable[:over]:
                c['grade'] = g + 1

# ---------- 学習用語・追加語（自作） ----------
SUBJECT_THEME = {'国語': 'kotoba', '算数': 'kazu', '理科': 'shizen', '社会': 'shakai', '生活': 'kurashi',
                 '学校': 'kurashi', '学び': 'kotoba', '情報': 'mono', '音楽': 'kotoba', '図工': 'kotoba',
                 '体育': 'kurashi', '保健': 'karada', '家庭': 'ie', '道徳': 'kokoro', '特活': 'kurashi', 'くらし': 'kurashi'}
NO_MERGE = {('かさ', 'かさ')}
TSV_POS = {'名': '名詞', '動': '動詞', '形': '形容詞', '形動': '形容動詞', '副': '副詞', '連語': '連語'}
by_key = {}
by_yomi = collections.defaultdict(list)
for c in cands:
    by_key[(c['hyoki'], to_hira(c['yomi']))] = c
    by_yomi[to_hira(c['yomi'])].append(c)


def merge_tsv(path, prefix):
    counter = 0
    for row in csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'):
        hy, yo, g, subj, p = row['表記'], row['よみ'], int(row['学年']), row['教科'], row['品詞']
        yo = to_hira(yo)
        row_hint = (row.get('hint') or '').strip()
        hit = by_key.get((hy, yo))
        if hit and (hy, yo) in NO_MERGE:
            hit = None   # 読みも表記も同じだが別の語（算数の「かさ」と傘）
        if not hit:
            want = TSV_POS.get(p, '名詞')
            for c in by_yomi.get(yo, []):
                if c['hyoki'] == hy or c.get('alt') == hy:
                    hit = c; break
                # かな見出しの語に読みで合わせるのは品詞がそろうときだけ（ようし＝感動詞 に 要旨 を重ねない）。
                # 「漢字では◯◯」が付いている語は、その字を含む形（水槽→水そう）のときだけ同じ語とみなす
                # （傘に算数のかさ、水仙に推薦、奥に億 を重ねない）
                if c['hyoki'] == yo and c['pos'].startswith(want[:2]):
                    if (hy, yo) in NO_MERGE and c.get('alt'):
                        continue
                    alt = c.get('alt') or ''
                    hk = set(re.findall(r'[一-鿿々]', hy))
                    if not alt or (hk and hk <= set(re.findall(r'[一-鿿々]', alt))) or (not hk and to_hira(hy) == c['hyoki']):
                        hit = c; break
        if hit:
            if hit['hyoki'] != hy:
                hit['alt'] = ''
                hit['hyoki'] = hy; hit['kgrade'] = kanji_grade(hy)
            hit['grade'] = g
            if subj != 'くらし':
                hit['tags'].append(subj)
            if not hit['theme']:
                hit['theme'] = SUBJECT_THEME[subj]
            if row_hint:
                hit['hint'] = (hit.get('hint', '') + ' ' + row_hint).strip()
        else:
            counter += 1
            c = {'id': f'{prefix}_{hy}', 'hyoki': hy, 'yomi': yo, 'alt': '', 'pos': TSV_POS.get(p, '名詞'),
                 'grade': g, 'kgrade': kanji_grade(hy), 'gosyu': '', 'theme': SUBJECT_THEME[subj],
                 'tags': [subj] if subj != 'くらし' else [], 'score': 0, 'thinking': False, 'src': prefix, 'pmw': None,
                 'hint': row_hint}
            cands.append(c); by_key[(hy, yo)] = c; by_yomi[yo].append(c)


merge_tsv(WORK / 'gakushu_yogo.tsv', 'g')
merge_tsv(WORK / 'tsuika.tsv', 't')
merge_tsv(WORK / 'tsuika2.tsv', 'a')   # 追加（福岡県の市町村・地名／ICT・生成AI・学習活動）2026-09-03

# ---------- 図鑑語彙（work/zukan_*.tsv）2026-09-04 ----------
# Yahoo!きっず図鑑を「参考」に見出しだけ足す（意味・例文は自作、work/entries/zukan_*.jsonl）。
# 列: 表記 / よみ / 学年 / 教科 / theme（この語だけは教科でなく直接テーマを指定する）
for _p in sorted(WORK.glob('zukan_*.tsv')):
    for row in csv.DictReader(open(_p, encoding='utf-8'), delimiter='\t'):
        hy, yo, g = row['表記'], to_hira(row['よみ']), int(row['学年'])
        subj, theme_id = row['教科'], row['theme']
        hit = by_key.get((hy, yo)) or next((c for c in by_yomi.get(yo, []) if c['hyoki'] == hy), None)
        if hit:
            if subj and subj not in hit['tags']:
                hit['tags'].append(subj)
            continue
        c = {'id': f'y_{hy}', 'hyoki': hy, 'yomi': yo, 'alt': '', 'pos': '名詞',
             'grade': g, 'kgrade': kanji_grade(hy), 'gosyu': '', 'theme': theme_id,
             'tags': [subj] if subj else [], 'score': 0, 'thinking': False, 'src': 'zukan', 'pmw': None,
             'hint': ''}
        cands.append(c); by_key[(hy, yo)] = c; by_yomi[yo].append(c)

# ---------- ことわざ・故事成語・慣用句・四字熟語（work/kotowaza.tsv）2026-09-04 ----------
# 列: 表記 / よみ（空なら機械読み。四字熟語は手で付けてある）/ 種類 / 学年 / hint（故事成語は由来のあらすじ）
# すでに載っている語（推敲・起承転結など）は、種類のタグと hint を足すだけ（意味は執筆者が current を見て直す）
KOTOWAZA_KINDS = ('ことわざ', '故事成語', '慣用句', '四字熟語')
sys.path.insert(0, str(ROOT / 'scripts'))
from furigana import reading_of as _reading_of
for row in csv.DictReader(open(WORK / 'kotowaza.tsv', encoding='utf-8'), delimiter='\t'):
    hy, kind, g = row['表記'], row['種類'], int(row['学年'])
    yo = to_hira(row['よみ'].strip()) or to_hira(_reading_of(hy))
    row_hint = (row.get('hint') or '').strip()
    hit = by_key.get((hy, yo)) or next((c for c in by_yomi.get(yo, []) if c['hyoki'] == hy), None)
    if hit:
        hit['tags'].append('国語'); hit['tags'].append(kind)
        hit['kind'] = kind
        if row_hint:
            hit['hint'] = (hit.get('hint', '') + ' ' + row_hint).strip()
        continue
    c = {'id': f'z_{hy}', 'hyoki': hy, 'yomi': yo, 'alt': '', 'pos': kind, 'grade': g, 'kgrade': kanji_grade(hy),
         'gosyu': '', 'theme': 'kotoba', 'tags': ['国語', kind], 'score': 0, 'thinking': False, 'src': 'kotowaza', 'pmw': None,
         'hint': row_hint, 'kind': kind}
    cands.append(c); by_key[(hy, yo)] = c; by_yomi[yo].append(c)

# ---------- 都道府県 ----------
pid = 0
for row in csv.DictReader(open(WORK / 'todofuken.tsv', encoding='utf-8'), delimiter='\t'):
    pid += 1
    hy, yo = row['表記'], row['よみ']
    c = by_key.get((hy, yo))
    if not c:
        c = {'id': f'p_{hy}', 'hyoki': hy, 'yomi': yo, 'alt': '', 'pos': '名詞', 'grade': 4, 'kgrade': kanji_grade(hy),
             'gosyu': 'K', 'theme': 'basho', 'tags': [], 'score': 0, 'thinking': False, 'src': 'todofuken', 'pmw': None}
        cands.append(c); by_key[(hy, yo)] = c; by_yomi[yo].append(c)
    c['tags'].append('社会')
    office = '都庁' if hy.endswith('都') else '府庁' if hy.endswith('府') else '道庁' if hy == '北海道' else '県庁'
    c['hint'] = f"都道府県。{office}所在地は{row['県庁所在地']}。{row['地方']}。"
    if row.get('名産'):
        c['hint'] += f"名産：{row['名産']}。"
    if row.get('観光'):
        c['hint'] += f"観光地：{row['観光']}。"

# ---------- 熟字訓（小学校） ----------
jid = 0
for f in FUHYO:
    if f.get('stage') != '小':
        continue
    hy, yo = f['word'], f['reading']
    if (hy, yo) in by_key:
        by_key[(hy, yo)]['tags'].append('とくべつな読み方'); continue
    if any(c['src'] == 'todofuken' and c['hyoki'].startswith(hy) for c in cands):
        continue
    hit = next((c for c in by_yomi.get(yo, []) if c['hyoki'] == yo), None)
    if hit:
        hit['hyoki'] = hy; hit['alt'] = ''; hit['kgrade'] = kanji_grade(hy); hit['tags'].append('とくべつな読み方'); continue
    jid += 1
    c = {'id': f'j_{hy}', 'hyoki': hy, 'yomi': yo, 'alt': '', 'pos': '名詞', 'grade': 2, 'kgrade': kanji_grade(hy),
         'gosyu': 'W', 'theme': '', 'tags': ['とくべつな読み方'], 'score': 0, 'thinking': False, 'src': 'fuhyo', 'pmw': None}
    cands.append(c); by_key[(hy, yo)] = c; by_yomi[yo].append(c)

# ---------- 国語の学習で使う言葉（work/manabi_kotoba.tsv）2026-12-14 ----------
# 考えを表す言葉（例を示す・関係・思考・くらべる・原因と結果・つなぐ）と、人物の性格・行動・気持ちを表す言葉。
# id がある行は、すでにある語にタグだけ足す（見出し・学年は変えない）。id が空の行は新しく立てる。
# 列: id / 表記 / よみ / 学年 / 品詞 / theme / タグ（カンマ区切り）/ 漢字では
_by_id = {c['id']: c for c in cands}
for row in csv.DictReader(open(WORK / 'manabi_kotoba.tsv', encoding='utf-8'), delimiter='\t'):
    tags = [t for t in row['タグ'].split(',') if t]
    if row['id']:
        c = _by_id[row['id']]
        c['tags'] += [t for t in tags if t not in c['tags']]
        continue
    hy, yo = row['表記'], to_hira(row['よみ'])
    if (hy, yo) in by_key:
        c = by_key[(hy, yo)]
        c['tags'] += [t for t in tags if t not in c['tags']]
        continue
    c = {'id': f'm_{hy}', 'hyoki': hy, 'yomi': yo, 'alt': row['漢字では'], 'pos': row['品詞'],
         'grade': int(row['学年']), 'kgrade': kanji_grade(hy), 'gosyu': '', 'theme': row['theme'],
         'tags': tags, 'score': 0, 'thinking': False, 'src': 'manabi', 'pmw': None, 'hint': ''}
    cands.append(c); by_key[(hy, yo)] = c; by_yomi[yo].append(c)

# ---------- 仕上げ ----------
for c in cands:
    if c['thinking']:
        c['tags'].append('考える言葉')
    c['tags'] = list(dict.fromkeys(c['tags']))
    if not c['theme']:
        c['theme'] = 'sonota' if c['pos'] in ('接続詞', '感動詞', '連語') else 'kotogara'
    c['sortKey'] = sort_key(c['yomi'])
    c['row'] = row_of(c['yomi'])
    c['note'] = f"漢字では「{c['alt']}」" if c.get('alt') else ''
    others = [o['hyoki'] for o in by_yomi.get(c['yomi'], []) if o is not c]
    hint = c.get('hint', '')
    if others:
        hint = (hint + ' ' if hint else '') + '同じ読みの別の語：' + '／'.join(others)
    c['hint'] = hint

POS_FIX = {'k26650': '名詞', 'k37100': '名詞', 'k112240': '名詞', 'k196700': '名詞',
           'k115850': '名詞',          # 将来（「将来する」とは言わない）
           'k42270': '名詞', 'k53850': '形容動詞', 'g_吸収': '名詞・する', 't_挙手': '名詞・する', 'k57980': '名詞', 'k26650': '動詞', 'k37100': '動詞', 'k112240': '動詞', 'k196690': '動詞', 'k11390': '形容動詞', 'k6800': '接続詞', 'k12620': '名詞・副詞', 'k158130': '名詞・副詞', 'k160760': '副詞', 'k162870': '形容詞', 'k166340': '形容動詞', 'k162880': '接続詞', 'k71080': '副詞・形容動詞', 'k65850': '副詞', 'g_寛容': '名詞・形容動詞', 'g_鑑賞': '名詞・する', 'k38040': '形容動詞・副詞', 'k110': '感動詞', 'k86180': '代名詞', 'k141380': '代名詞', 'k147450': '感動詞・副詞', 'k148800': '接続詞', 'g_誠実': '名詞・形容動詞', 'k132300': '名詞・副詞', 'g_検索': '名詞・する', 'g_検算': '名詞・する', 'g_考察': '名詞・する', 'g_構成': '名詞・する', 'k72260': '名詞', 'k77730': '名詞', 'g_公正': '名詞・形容動詞', 'k95120': '名詞・形容動詞', 'g_作詞': '名詞・する', 'g_作曲': '名詞・する', 'g_指揮': '名詞・する', 'k99740': '名詞', 'k111120': '形容動詞', 'k98990': '副詞', 'k108220': '形容動詞', 'k120660': '名詞・形容動詞', 'k147180': '名詞・副詞', 'k147010': '形容動詞・副詞', 'g_録画': '名詞・する', 'g_ろ過': '名詞・する', 'k271040': '代名詞', 'k271290': '代名詞', 'k172390': '名詞・形容動詞', 'k174650': '名詞・形容動詞', 'k168170': '接続詞', 'k217850': '名詞・形容動詞', 'k215260': '名詞・形容動詞', 'k214890': '名詞・形容動詞', 'k212480': '副詞・する', 'k207980': '副詞・する', 'g_沸騰': '名詞・する', 'k220720': '名詞・形容動詞', 'k221670': '名詞・形容動詞', 'k224210': '名詞・形容動詞', 'k226820': '名詞・形容動詞', 't_分別': '名詞・する', 'k202410': '名詞・する', 'g_反比例': '名詞・する', 'k204040': '副詞・する', 'k199100': '副詞・する', 'k207810': '名詞・形容動詞', 'k210120': '名詞・形容動詞', 'g_排出': '名詞・する', 'g_配列': '名詞・する', 'g_発育': '名詞・する', 'g_発声': '名詞・する', 'g_発電': '名詞・する', 'g_発芽': '名詞・する', 't_配膳': '名詞・する', 'k253850': '名詞・形容動詞', 'k255710': '名詞・形容動詞', 'k256120': '名詞・形容動詞', 'k256700': '名詞・形容動詞', 'g_黙読': '名詞・する', 'k244970': '名詞・形容動詞', 'k236310': '副詞', 'k236440': '名詞・する', 'k236360': '形容動詞・副詞', 'k180660': '名詞', 'k180840': '感動詞', 'k181690': '名詞・する', 'k258590': '感動詞', 'k264280': '名詞・形容動詞', 'k235230': '名詞・形容動詞', 'g_誠実': '名詞・形容動詞', 'k147180': '名詞・副詞', 'k147010': '形容動詞・副詞'}   # 検品で見つかった品詞のずれ
ALT_FIX = {'k125760': '素敵', 'k1230': '赤々と', 'k29080': '踊り出す', 'k145430': '耐える', 'k163710': '釣り針', 'k60410': '切り替える', 'k84450': '子猫', 'k84900': '子豚', 'k85730': '子山羊', 'k129990': '整頓', 'k124110': '隙間', 'k980': '扇ぐ', 'k161060': '就く', 'k161080': '次ぐ', 'k270830': '湧く', 'k204100': '腫れる', 'k204250': '版', 'k217010': '拭く', 'k126940': '隅', 'k201310': '華々しい', 'k201450': '華やか', 'k237630': '眉', 'k237640': '繭', 'k85080': '駒'}          # すてき（国語研の表記「素的」は今はふつうでない）
DROP_IDS = {'k21240',                  # 運動場「うんどうば」（子どもの辞典は うんどうじょう だけ）
            'k78560', 'k123460', 'k169270', 'k251170', 'k175640', 'k272040', 'k246070', 'k187300', 'k211460'}                  # 工夫「こうふ」（工事の働き手。子どもの語ではない。くふう は別に載る）
# 漢字で出すと別の語に見える見出しは、かなで出す（骨＝こつ、大分＝だいぶ など。子どもの辞典の見出しに合わせる）
RENAME_ID = {'k83300': 'こつ', 'k80430': 'ごく', 'k97270': 'じき', 'k97520': 'じきに', 'k149810': 'たび',
             'k144660': 'だいぶ', 'k236920': 'まなこ', 'k119110': 'しん', 'k87370': 'こんにちは', 'k163270': 'つもり', 'k200790': '波止場', 'k198310': '柱時計', 'k229310': 'ほほえむ', 'k247350': '目指す', 'k248970': '申し訳ない', 'k241340': '見つける', 'k241270': '見つかる'}
for c in cands:
    if c['id'] in POS_FIX:
        c['pos'] = POS_FIX[c['id']]
    if c['id'] in ALT_FIX:
        c['alt'] = ALT_FIX[c['id']]
        c['note'] = f"漢字では「{c['alt']}」"
    if c['id'] in RENAME_ID:
        old_hy = c['hyoki']
        c['hyoki'] = RENAME_ID[c['id']]
        if re.search(r'[一-鿿々]', old_hy) and not re.search(r'[一-鿿々]', c['hyoki']):
            c['alt'] = old_hy
            c['note'] = f"漢字では「{old_hy}」"
        else:
            c['alt'] = ''
            c['note'] = ''
        c['kgrade'] = kanji_grade(c['hyoki'])
cands = [c for c in cands if c['id'] not in DROP_IDS]
seen = set(); uniq = []
for c in sorted(cands, key=lambda c: (c['sortKey'], c['id'])):
    k = (c['hyoki'], c['yomi'], c.get('alt', ''))
    if k in seen:
        continue
    seen.add(k); uniq.append(c)
cands = uniq

print('見出し語', len(cands))
print('学年', sorted(collections.Counter(c['grade'] for c in cands).items()))
print('品詞', collections.Counter(c['pos'] for c in cands).most_common())
print('なかま', collections.Counter(c['theme'] for c in cands).most_common())
print('出どころ', collections.Counter(c['src'] for c in cands))
print('タグ', collections.Counter(t for c in cands for t in c['tags']).most_common(30))
print('漢字では', sum(1 for c in cands if c['alt']))

head = {
    'editionLabel': '第1版',
    'themes': [{'id': t[0], 'label': t[1]} for t in THEMES],
    'pos': ['名詞', '名詞・する', '動詞', '形容詞', '形容動詞', '名詞・形容動詞', '副詞', '名詞・副詞', '連体詞', '接続詞', '感動詞', '代名詞', '連語', 'ことわざ', '故事成語', '慣用句', '四字熟語', 'その他'],
    'subjects': ['国語', '算数', '理科', '社会', '生活', '学校', '学び', '情報', '音楽', '図工', '体育', '保健', '家庭', '道徳', '特活', 'ことわざ', '故事成語', '慣用句', '四字熟語', '考える言葉', 'とくべつな読み方'],
    'words': [{k: c[k] for k in ('id', 'hyoki', 'yomi', 'alt', 'pos', 'grade', 'kgrade', 'theme', 'tags', 'sortKey', 'row', 'note', 'hint', 'kind') if k in c} for c in cands],
}
json.dump(head, open(WORK / 'headwords.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

bdir = WORK / 'batches'; bdir.mkdir(exist_ok=True)
if '--batches' not in sys.argv:
    print('batches: そのまま（作り直すときは --batches）')
    sys.exit(0)
for f in bdir.glob('batch_*.json'):
    f.unlink()
SIZE = 120
for i in range(0, len(cands), SIZE):
    chunk = cands[i:i + SIZE]
    out = [{'id': c['id'], 'hyoki': c['hyoki'], 'yomi': c['yomi'], 'pos': c['pos'], 'grade': c['grade'],
            'theme': THEME_LABEL[c['theme']], 'tags': c['tags'],
            'hint': ((c['note'] + '。 ' + c['hint']) if c['hint'] else c['note']) if c['note'] else c['hint']} for c in chunk]
    (bdir / f'batch_{i // SIZE + 1:02d}.json').write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')
print('batches', len(list(bdir.glob('batch_*.json'))))
