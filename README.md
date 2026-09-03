# デジタル国語辞典（School Stock）

小学生が自分で引く国語辞典の静的サイトです（GitHub Pages）。最初の画面は題と検索の箱だけ。言葉を入れると、その場に意味と例文が出ます。漢字1字を入れると、その漢字の読み・画数・部首と、その漢字を使う言葉も同じ箱から出ます。全部の漢字にふりがな。付録に学年別漢字表（1026字）。

書体はクレー（[Klee One](https://fonts.google.com/specimen/Klee+One)・Google Fonts）。

## 画面

| ページ | 何をするところか |
|---|---|
| `index.html` | **検索が主役**。打つと候補の言葉が並び、選ぶと意味と例文。箱に言葉を入れる → 意味・例文・関連する言葉・使われている漢字。「うれしいの反対は？」「観察とは」のような聞き方もそのまま受ける。語ごとに **Geminiに聞く**（質問文をコピーして Gemini を開く。質問は「くわしく教えて／クイズを出して／にた言葉とのちがい」の3種） |
| `ichiran.html` | 先生向けの一覧。学年・あいうえお順・学習の言葉（教科）・なかま・ことばの種類でしぼって眺める。`?theme=`・`?subject=`・`?grade=` で開ける |
| `kanji.html` | 学年別漢字表。学年・読み・画数・部首・その漢字を使う言葉（辞典へリンク） |

学校で使うAIはGeminiという前提で、AIへの導線はGeminiだけ（コピー → 開く → 貼り付け）。子どもの名前は渡さない。

**English**（上の帯の切り替え）：外国につながる子と保護者のために、全部の意味にやさしい英語（A2くらい・12語以内）の説明を付けてある。候補の一覧も英語で見られ、Geminiへの質問にも「やさしい日本語と英語の両方で」の一文が入る。英語は `work/en/en_*.jsonl`（書き方は `docs/英語の説明の書き方.md`）。

## 中身

| | 語数・字数 | 何が引けるか |
|---|---|---|
| 学年別漢字表（`kanji.html`） | 1026字 | 学年・音読み・訓読み（小学校で習う読み／中学校以上の読み）・画数・部首・とくべつな読み方・その漢字を使う言葉（辞典へリンク） |

しぼりこみ：学年（1〜6）／あいうえお順（行）／学習の言葉（国語・算数・理科・社会・生活・学校・情報・音楽・図工・体育・保健・家庭・道徳・特活・考える言葉・とくべつな読み方）／なかま（16分野）／ことばの種類（品詞）。ふりがなは切り替えできる。

## 見出し語の選び方

- 国立国語研究所「教育基本語彙データベース」（CC BY 4.0）に載る語のうち、語彙配当が小学校段階のもので、7種の語彙表に多く載る語か、学校向けの表（田中・池原・中央教育研究所・児童言語研究会）に載る語
- 学習指導要領（平成29年告示）の各教科の学習用語（算数の〔用語・記号〕、国語の言葉のきまり、理科・社会の基本語など）を自作リストで追加（`work/gakushu_yogo.tsv`）
- 今の学校生活の言葉（タブレット・提出箱・給食当番など）を追加（`work/tsuika.tsv`）
- 都道府県47・小学校で習う熟字訓
- 差別語・不快語・古い言い方・語の断片は落とした（`work/drop_words.txt`）
- 学年は目安。各語彙表の学年段階を重みつきで平均し、漢字の配当学年で補正して1〜6年に振った。学習用語は学習指導要領の学年を優先

## 検品（2周目）

書いたあと、別の読み手（校閲役）が全語を4観点で見た：A 意味が正しいか／B その学年で読めるか／C AIっぽくないか（混ぜ書き・二つの意味の同居も）／D 例文が場面になっているか。`work/kenpin/result_*.json` に判定と直し案、`scripts/apply_kenpin.py` で反映。直したのは約16%。
機械検査は3本：`check_ai.py`（言い回し・循環定義）・`check_yomi.py`（読みを形態素解析と突き合わせ）・`check_mazegaki.py`（混ぜ書き。友だち・朝ごはん などの教科書表記は残す）。

## 意味・例文の書き方

**意味と例文はすべて自作**です。辞典や教科書の本文は一切写していません。
書く前に「AIっぽい表現」を定義し、機械で検査しました：

- `docs/AIっぽい表現の定義.md` … 書かない言葉の表（記号・語尾・中身・子ども向けに特有のもの）と、書き方の型
- `docs/書き方の型.md` … 品詞ごとの意味の型・例文の型・学年の書き分け
- `scripts/check_ai.py` ＋ `scripts/ng_patterns.txt` … 全項目の機械検査（循環定義・例文に見出し語が入っているか・長さも見る）

## ファイル構成

```text
.
├── index.html            # ことば辞典（検索が主役）
├── ichiran.html          # ことばの一覧（先生向け・しぼりこみ）
├── kanji.html            # 付録・学年別漢字表
├── assets/
│   ├── styles.css        # 共通（色・ふりがな・一覧の画面）
│   ├── search.css        # 検索の画面
│   ├── search.js         # 検索の画面（聞き方の解釈・Geminiに聞く）
│   ├── app.js            # 一覧
│   └── kanji_app.js      # 漢字表
├── data/
│   ├── words.js          # 辞典データ（scripts/build_data.py が作る。英語の説明も入る）
│   └── kanji.js          # 漢字データ（scripts/build_kanji.py が作る）
├── docs/                 # AIっぽい表現の定義・書き方の型・執筆依頼テンプレ
├── scripts/
│   ├── build_wordlist.py # 見出し語の選定 → work/headwords.json, work/batches/
│   ├── build_data.py     # 執筆結果を合わせて data/words.js を組む（ふりがなを機械付け）
│   ├── build_kanji.py    # 文科省の音訓表＋KANJIDIC2 → data/kanji.js
│   ├── furigana.py       # ふりがな（fugashi + unidic-lite）
│   ├── check_ai.py       # AIっぽい表現の機械検査
│   ├── audit_entries.py  # 執筆結果の形の検査
│   └── radicals.py       # 部首214の呼び名
└── work/
    ├── sources/          # 一次資料（出典と利用条件は work/sources/README.md）
    ├── headwords.json    # 見出し語リスト
    ├── batches/          # 執筆バッチ（120語ずつ）
    ├── entries/          # 執筆結果（JSON Lines。同じidはあとのファイルが勝つ。手直しは zzz_hand*.jsonl）
    ├── kenpin/           # 2周目検品の判定と直し案
    └── en/               # 英語の説明（意味ごと）
```

## 組み直し方

```bash
python3 scripts/build_wordlist.py     # 見出し語を選び直す（work/headwords.json・batches/）
python3 scripts/check_ai.py work/entries/*.jsonl   # 執筆結果の検査（言葉）
python3 scripts/audit_entries.py      # 執筆結果の検査（形＝id重複・数・長さ・未執筆）
python3 scripts/build_data.py         # data/words.js
python3 scripts/build_kanji.py        # data/kanji.js
```

ふりがなには `fugashi` と `unidic-lite` が要ります（`pip install fugashi unidic-lite`）。

## 出典

- 国立国語研究所「教育基本語彙データベース」（『教育基本語彙の基本的研究―増補改訂版―』2009）CC BY 4.0 — 見出し語の選定に使用
- 文部科学省「小学校学習指導要領（平成29年告示）」別表 学年別漢字配当表、「音訓の小・中・高等学校段階別割り振り表」（平成29年3月）— 漢字の学年と読み
- KANJIDIC2（Electronic Dictionary Research and Development Group）CC BY-SA 4.0 — 画数と部首番号（`data/kanji.js` の画数・部首はこのライセンスに従う）
- 分類語彙表（国立国語研究所）の分類番号 — 「なかま」の分け方
- 松下ほか（2025）「小中学校の学年別語彙配当を定めるための頻度データと基本語彙表の統合と比較」計量国語学35(2) — 学年の振り方の参考

© School Stock
