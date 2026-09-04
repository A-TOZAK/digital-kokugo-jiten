/* デジタル国語辞典 — 検索が主役の画面。箱に入れると候補の言葉が並び、選ぶと意味と例文 */
const DATA = window.KOKUGO_WORDS;
const KANJI = (window.KOKUGO_KANJI && window.KOKUGO_KANJI.kanji) || {};
const GRADE_COLORS = { 1: "var(--g1)", 2: "var(--g2)", 3: "var(--g3)", 4: "var(--g4)", 5: "var(--g5)", 6: "var(--g6)" };
const PAGE = 30;
const GEMINI_URL = "https://gemini.google.com/app";

const words = DATA.words.map((r) => ({
  id: r[0], hyoki: r[1], yomi: r[2], sortKey: r[3], row: r[4], grade: r[5], pos: r[6], theme: r[7],
  tags: r[8] ? r[8].split(",") : [], kgrade: r[9], imi: r[10], reibun: r[11], kanren: r[12], hyokiRuby: r[13], note: r[14], en: r[15] || [], yurai: r[16] || "",
}));
words.sort((a, b) => (a.sortKey < b.sortKey ? -1 : a.sortKey > b.sortKey ? 1 : 0));
const byId = new Map(words.map((w) => [w.id, w]));

function toHira(s) { return String(s || "").replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60)); }
function stripRuby(s) { return String(s || "").replace(/\{[^}]*\}/g, ""); }
function norm(v) { return toHira(String(v || "")).toLowerCase().replace(/[\s　]+/g, ""); }
function esc(v) {
  return String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}
function rubyHtml(s) {
  return esc(s).replace(/([一-鿿々〆]+)\{([^}]*)\}/g, (m, k, y) => (y ? `<ruby>${k}<rt>${y}</rt></ruby>` : k));
}
function rubyReadings(s) { const o = []; String(s || "").replace(/\{([^}]*)\}/g, (m, y) => { o.push(y); return m; }); return o.join(""); }
/* 「ことわざ」「四字熟語」と打てば、その種類の語が一覧で出るように、種類のタグも検索の中身に入れる */
const KIND_TAGS = ["ことわざ", "故事成語", "慣用句", "四字熟語"];
function noteKanji(w) { const m = /「(.+?)」/.exec(w.note || ""); return m ? m[1] : ""; }
function hasKanji(s) { return /[一-鿿]/.test(s); }

for (const w of words) {
  w.head = norm(w.hyoki + "|" + w.yomi + "|" + noteKanji(w));
  w.headExact = [norm(w.hyoki), norm(w.yomi), norm(noteKanji(w))].filter(Boolean);
  w.body = norm(w.imi.map(stripRuby).join("|") + "|" + w.imi.map(rubyReadings).join("|") + "|" + w.reibun.map(stripRuby).join("|") + "|" + w.kanren.join("|") + "|" + stripRuby(w.yurai) + "|" + w.tags.filter((t) => KIND_TAGS.includes(t)).join("|"));
}

/* 「うれしいの反対は？」「観察とは」のような聞き方から、引く言葉を取り出す */
const MODE_RE = /の(反対|はんたい|逆|ぎゃく|(にた|似た|おなじ|同じ)(言葉|ことば|いみ|意味)|使い方|つかいかた|いみ|意味|れいぶん|例文)(の(言葉|ことば))?(は|って|とは|を教えて|をおしえて|教えて|おしえて|ですか|です)?$/;
const TAIL_RE = /(ってなに|って何|とはなに|とは何|ってどういう(意味|いみ)|ってなんですか|とはなんですか|を(教えて|おしえて)|(教えて|おしえて)|とは|って|ですか|でしょうか)$/;
function parseQuery(raw) {
  let q = String(raw || "").trim().replace(/[?？!！。、\s　]+$/g, "");
  if (!q) return { q: "", mode: "" };
  let mode = "";
  const m = MODE_RE.exec(q);
  if (m && m.index > 0) {
    mode = /反対|はんたい|逆|ぎゃく/.test(m[1]) ? "反対の言葉" : /にた|似た|おなじ|同じ/.test(m[1]) ? "にた言葉" : "";
    q = q.slice(0, m.index);
  } else {
    const t = TAIL_RE.exec(q);
    if (t && t.index > 0) q = q.slice(0, t.index);
  }
  return { q: q.trim(), mode };
}

function search(rawQuery) {
  const { q: term, mode } = parseQuery(rawQuery);
  const q = norm(term);
  if (!q) return { term, mode, hits: [], kanji: null };
  const exact = [], prefix = [], inHead = [], inBody = [];
  for (const w of words) {
    if (w.headExact.includes(q)) exact.push(w);
    else if (w.headExact.some((h) => h.startsWith(q))) prefix.push(w);
    else if (w.head.includes(q)) inHead.push(w);
    else if (q.length >= 2 && w.body.includes(q)) inBody.push(w);
  }
  const byGrade = (a, b) => a.grade - b.grade || (a.sortKey < b.sortKey ? -1 : 1);
  exact.sort(byGrade); prefix.sort(byGrade); inHead.sort(byGrade); inBody.sort(byGrade);
  const kanji = (term.length === 1 && KANJI[term]) ? term : null;
  let hits = exact.concat(prefix, inHead, inBody);
  let loose = false;
  if (!hits.length && hasKanji(term) && term.length >= 4) {
    hits = looseSearch(term); loose = hits.length > 0;
  }
  return { term, mode, hits, kanji, loose };
}

/* 漢字が1字ちがう・送りがながちがう（笑う角には福きたる／笑う門には福来たる）ときの、近い形の言葉さがし。
   かなの部分（2字以上）が全部その言葉の読みに入っていて、漢字の半分以上が見出しに入っている語を、漢字の一致が多い順に出す */
function looseSearch(term) {
  const t = toHira(term);
  const runs = (t.match(/[ぁ-ゖー]{2,}/g) || []);
  const ks = Array.from(new Set(t.match(/[一-鿿々]/g) || []));
  if (!runs.length && ks.length < 2) return [];
  const need = Math.ceil(ks.length / 2);
  const out = [];
  for (const w of words) {
    if (w.hyoki.length < 3) continue;
    const yomi = toHira(w.yomi);
    if (!runs.every((r) => yomi.includes(r))) continue;
    const hit = ks.filter((k) => w.hyoki.includes(k)).length;
    if (ks.length && hit < need) continue;
    out.push([hit, w]);
  }
  out.sort((a, b) => b[0] - a[0] || a[1].grade - b[1].grade);
  return out.slice(0, 20).map((x) => x[1]);
}

/* ===== 表示 ===== */
const state = { raw: "", shown: PAGE, selected: null, askKind: new Map() };

function kanjiChips(hyoki) {
  const seen = new Set(); const out = [];
  for (const ch of hyoki) {
    if (!hasKanji(ch) || seen.has(ch)) continue;
    seen.add(ch);
    const k = KANJI[ch];
    out.push(`<button type="button" data-q="${ch}">${ch}<span class="g">${k ? `${k.g}年` : "中学校以上"}</span></button>`);
  }
  return out.join("");
}

const ASK_KINDS = [
  { id: "kuwashiku", label: "くわしく教えて" },
  { id: "quiz", label: "クイズを出して" },
  { id: "chigai", label: "にた言葉とのちがい" },
];
function askText(w, kind) {
  const g = w.grade, name = `${w.hyoki}（${w.yomi}）`;
  const imi = stripRuby(w.imi[0] || "");
  const tail = document.body.classList.contains("show-en") ? "\nわたしは日本語がまだあまり分かりません。やさしい日本語と、かんたんな英語の両方で答えてください。" : "";
  return askBody(w, kind, g, name, imi) + tail;
}
function askBody(w, kind, g, name, imi) {
  if (kind === "quiz") {
    return `わたしは小学${g}年生です。国語の言葉「${name}」をおぼえたいです。この辞典には「${imi}」と書いてあります。\nこの言葉のクイズを1問ずつ出してください（意味をえらぶ問題、文のあなうめ、正しい使い方をえらぶ問題など）。わたしが答えたら、合っているかを教えてから、次の問題を出してください。3問で終わりにしてください。`;
  }
  if (kind === "chigai") {
    const others = w.kanren.slice(0, 2).map((k) => `「${k}」`).join("");
    return `わたしは小学${g}年生です。国語の言葉「${name}」と、にた言葉${others || "（にた言葉）"}のちがいを、小学${g}年生にわかるように教えてください。この辞典には「${imi}」と書いてあります。\nそれぞれの言葉を使った例文を1つずつ書いて、どんなときにどちらを使うかを説明してください。さいごに、使い分けの問題を1つ出してください。`;
  }
  return `わたしは小学${g}年生です。国語の言葉「${name}」について教えてください。この辞典には「${imi}」と書いてあります。\n1. 意味を、小学${g}年生にわかる言葉で、もう少しくわしく\n2. 使い方の例文を3つ\n3. さいごに、この言葉を使った短い文をわたしに1つ作らせて、直してください\n一度に全部書かず、1から順に、わたしの返事を待ってから進めてください。`;
}

function senseHtml(w) {
  return w.imi.map((s, i) => `
    <div class="sense">
      <p class="imi">${w.imi.length > 1 ? `<span class="num">${"①②③④⑤"[i]}</span>` : ""}${rubyHtml(s)}</p>
      ${w.en[i] ? `<p class="en">${esc(w.en[i])}</p>` : ""}
      ${w.reibun[i] ? `<p class="rei">${rubyHtml(w.reibun[i])}</p>` : ""}
    </div>`).join("");
}

/* 選んだ語（意味・例文・関連・漢字・Geminiに聞く） */
function entryHtml(w) {
  const kind = state.askKind.get(w.id) || "kuwashiku";
  const tags = w.tags.filter((t) => t !== "とくべつな読み方");
  return `
  <article class="hit open entry" data-id="${w.id}" style="--grade-color:${GRADE_COLORS[w.grade]}">
    <div class="hit-head">
      <span class="word">${rubyHtml(w.hyokiRuby)}</span>
      ${!hasKanji(w.hyoki) && toHira(w.hyoki) !== w.yomi ? `<span class="yomi">${esc(w.yomi)}</span>` : ""}
      <span class="grade">${w.grade}年</span>
      <span class="pos">${esc(w.pos)}</span>
      ${w.note ? `<span class="note">${rubyHtml(w.note)}</span>` : ""}
    </div>
    ${senseHtml(w)}
    ${w.yurai ? `<div class="yurai"><span class="lab">もとになった話</span><p>${rubyHtml(w.yurai)}</p></div>` : ""}
    <div class="detail">
      <dl>
        ${w.kanren.length ? `<div class="row"><dt>関連する言葉</dt><dd class="chips">${w.kanren.map((k) => `<button type="button" data-q="${esc(k)}">${esc(k)}</button>`).join("")}</dd></div>` : ""}
        ${hasKanji(w.hyoki) ? `<div class="row"><dt>使われている漢字</dt><dd class="chips">${kanjiChips(w.hyoki)}</dd></div>` : ""}
        ${tags.length ? `<div class="row"><dt>学習の言葉</dt><dd class="chips">${tags.map((t) => `<a href="ichiran.html?subject=${encodeURIComponent(t)}">${esc(t)}</a>`).join("")}</dd></div>` : ""}
      </dl>
      <div class="ask" data-ask="${w.id}">
        <div class="ask-head"><span class="label">Geminiに聞く</span><span class="sub">しつもんをコピーして、Geminiにはりつけます</span></div>
        <div class="ask-kinds">${ASK_KINDS.map((k) => `<button type="button" data-kind="${k.id}" class="${k.id === kind ? "on" : ""}">${k.label}</button>`).join("")}</div>
        <div class="ask-text">${esc(askText(w, kind))}</div>
        <div class="ask-buttons">
          <button type="button" data-copy="${w.id}">コピーする</button>
          <button type="button" class="primary" data-gemini="${w.id}">Geminiをひらく</button>
        </div>
      </div>
      ${window.KOKUGO_FORM && window.KOKUGO_FORM.link("fix", w.hyoki) ? `<p class="report"><a href="${esc(window.KOKUGO_FORM.link("fix", w.hyoki))}" target="_blank" rel="noopener">この言葉のまちがいを見つけたら教える</a></p>` : ""}
    </div>
  </article>`;
}

/* 候補の1行：見出し・読み・学年・意味のさわり */
function candHtml(w) {
  const snip = stripRuby(w.imi[0] || "");
  return `
  <li class="cand" style="--grade-color:${GRADE_COLORS[w.grade]}">
    <button type="button" data-open="${w.id}">
      <span class="word">${rubyHtml(w.hyokiRuby)}</span>
      ${!hasKanji(w.hyoki) && toHira(w.hyoki) !== w.yomi ? `<span class="yomi">${esc(w.yomi)}</span>` : ""}
      <span class="grade">${w.grade}年</span>
      ${w.note ? `<span class="note">${rubyHtml(w.note)}</span>` : ""}
      <span class="snip${w.en[0] ? "" : " keep"}">${esc(snip.length > 38 ? snip.slice(0, 38) + "…" : snip)}</span>
      ${w.en[0] ? `<span class="snip-en">${esc(w.en[0])}</span>` : ""}
    </button>
  </li>`;
}

function kanjiCardHtml(ch) {
  const k = KANJI[ch];
  const uses = words.filter((w) => w.hyoki.includes(ch)).sort((a, b) => a.grade - b.grade).slice(0, 12);
  const on = k.on.concat(k.onHi.map((x) => `${x}（中学校以上）`)).join("・") || "—";
  const kun = k.kun.concat(k.kunHi.map((x) => `${x}（中学校以上）`)).join("・") || "—";
  return `
  <div class="kanji-card">
    <div class="glyph">${ch}</div>
    <div class="kdata">
      <div class="kg">${k.g}年で習う漢字</div>
      <div><span class="lab">音読み</span><b>${esc(on)}</b>　<span class="lab">訓読み</span><b>${esc(kun)}</b></div>
      <div><span class="lab">画数</span><b>${k.s}画</b>　<span class="lab">部首</span><b>${esc(k.rad)}（${esc(k.radName || "")}）</b>　<a href="kanji.html#${encodeURIComponent(ch)}">漢字表で見る</a></div>
      ${uses.length ? `<div class="chips" style="margin-top:6px">${uses.map((w) => `<button type="button" data-open="${w.id}">${esc(w.hyoki)}<span class="g">${w.grade}年</span></button>`).join("")}</div>` : ""}
    </div>
  </div>`;
}

let lastHits = [];
function render() {
  const body = document.body;
  const results = document.querySelector("#results");
  const raw = state.raw;
  document.querySelector("#clearQuery").hidden = !raw;
  if (!raw.trim()) {
    body.classList.remove("has-query");
    results.hidden = true;
    lastHits = [];
    return;
  }
  body.classList.add("has-query");
  results.hidden = false;
  const r = search(raw);
  lastHits = r.hits;
  if (state.selected && !byId.has(state.selected)) state.selected = null;
  /* 候補が1つだけなら、そのまま開く */
  if (!state.selected && r.hits.length === 1 && !r.kanji) state.selected = r.hits[0].id;

  const parts = [];
  if (r.term !== raw.trim()) parts.push(`「${esc(r.term)}」で引きました`);
  if (r.mode) parts.push(`${r.mode}は「関連する言葉」を見てください`);
  if (r.loose) parts.push("その形の言葉はないので、近い形の言葉を出しています");
  parts.push(r.hits.length ? `候補 ${r.hits.length.toLocaleString("ja-JP")}語` : "");
  document.querySelector("#resultLine").innerHTML = parts.filter(Boolean).join("　");
  document.querySelector("#kanjiSlot").innerHTML = r.kanji ? kanjiCardHtml(r.kanji) : "";

  const sel = state.selected ? byId.get(state.selected) : null;
  document.querySelector("#entrySlot").innerHTML = sel ? entryHtml(sel) : "";

  const shown = r.hits.slice(0, state.shown);
  const others = sel ? shown.filter((w) => w.id !== sel.id) : shown;
  document.querySelector("#listLabel").hidden = !(sel && others.length);
  document.querySelector("#hits").innerHTML = others.map(candHtml).join("");
  const rest = r.hits.length - shown.length;
  const more = document.querySelector("#more");
  more.hidden = rest <= 0;
  if (rest > 0) more.textContent = `つづきを見る（あと${rest.toLocaleString("ja-JP")}語）`;
  document.querySelector("#none").hidden = r.hits.length > 0 || !!r.kanji;
}

function setQuery(raw, { pushHash = true, focus = false } = {}) {
  state.raw = raw;
  state.shown = PAGE;
  state.selected = null;
  const input = document.querySelector("#q");
  if (input.value !== raw) input.value = raw;
  render();
  if (pushHash) history.replaceState(null, "", raw.trim() ? "#q=" + encodeURIComponent(raw.trim()) : location.pathname);
  if (focus) input.focus();
  window.scrollTo({ top: 0 });
}

function openWord(id, { keepQuery = false } = {}) {
  const w = byId.get(id);
  if (!w) return;
  if (!keepQuery || !state.raw.trim()) {
    state.raw = w.hyoki;
    document.querySelector("#q").value = w.hyoki;
  }
  state.selected = id;
  state.shown = PAGE;
  render();
  history.replaceState(null, "", "#w=" + encodeURIComponent(id));
  window.scrollTo({ top: 0 });
}

let toastTimer = null;
function toast(msg) {
  const t = document.querySelector("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 2600);
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch (e) {
    const ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e2) { ok = false; }
    ta.remove();
    return ok;
  }
}

function openFromHash() {
  const h = decodeURIComponent(location.hash || "");
  if (h.startsWith("#w=")) openWord(h.slice(3));
  else if (h.startsWith("#q=")) setQuery(h.slice(3), { pushHash: false });
}

function init() {
  document.querySelector("#footCount").textContent = words.length.toLocaleString("ja-JP");
  document.querySelectorAll("[data-edition-label]").forEach((el) => { el.textContent = DATA.config.editionLabel || el.textContent; });
  const input = document.querySelector("#q");
  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => setQuery(input.value), 80);
  });
  /* Enter＝いちばん上の候補を開く */
  document.querySelector("#searchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    setQuery(input.value);
    if (!state.selected && lastHits.length) openWord(lastHits[0].id, { keepQuery: true });
    input.blur();
  });
  document.querySelector("#clearQuery").addEventListener("click", () => setQuery("", { focus: true }));
  document.querySelector("#tries").addEventListener("click", (e) => {
    const b = e.target.closest("[data-try]"); if (b) setQuery(b.dataset.try);
  });
  document.querySelector("#more").addEventListener("click", () => { state.shown += PAGE * 2; render(); });
  const enToggle = document.querySelector("#enToggle");
  enToggle.addEventListener("change", (e) => {
    document.body.classList.toggle("show-en", e.target.checked);
    try { localStorage.setItem("kokugo-en", e.target.checked ? "1" : "0"); } catch (err) { /* そのまま */ }
    render();
  });
  try {
    if (localStorage.getItem("kokugo-en") === "1") { enToggle.checked = true; document.body.classList.add("show-en"); }
    /* ?en=1 で開いたときも English 入りにする（先生が英語つきのリンクを配るとき用） */
    if (new URLSearchParams(location.search).get("en") === "1") { enToggle.checked = true; document.body.classList.add("show-en"); }
  } catch (err) { /* そのまま */ }
  document.querySelector("#rubyToggle").addEventListener("change", (e) => {
    document.body.classList.toggle("no-ruby", !e.target.checked);
    try { localStorage.setItem("kokugo-ruby", e.target.checked ? "1" : "0"); } catch (err) { /* 保存できなくてもよい */ }
  });
  try {
    if (localStorage.getItem("kokugo-ruby") === "0") { document.querySelector("#rubyToggle").checked = false; document.body.classList.add("no-ruby"); }
  } catch (err) { /* そのまま */ }

  document.querySelector("#results").addEventListener("click", async (e) => {
    const t = e.target;
    const q = t.closest("[data-q]");
    if (q) { setQuery(q.dataset.q); return; }
    const op = t.closest("[data-open]");
    if (op) { openWord(op.dataset.open, { keepQuery: true }); return; }
    const kind = t.closest("[data-kind]");
    if (kind) {
      const id = kind.closest("[data-ask]").dataset.ask;
      state.askKind.set(id, kind.dataset.kind);
      render();
      return;
    }
    const cp = t.closest("[data-copy]");
    if (cp) {
      const w = byId.get(cp.dataset.copy);
      const ok = await copyText(askText(w, state.askKind.get(w.id) || "kuwashiku"));
      toast(ok ? "しつもんをコピーしました" : "コピーできませんでした。文をえらんでコピーしてください");
      return;
    }
    const gm = t.closest("[data-gemini]");
    if (gm) {
      const w = byId.get(gm.dataset.gemini);
      const ok = await copyText(askText(w, state.askKind.get(w.id) || "kuwashiku"));
      toast(ok ? "コピーしました。Geminiにはりつけてね" : "Geminiをひらきます。しつもんは自分でコピーしてね");
      window.open(GEMINI_URL, "_blank", "noopener");
      return;
    }
  });

  window.addEventListener("hashchange", openFromHash);
  openFromHash();
  if (!state.raw) input.focus({ preventScroll: true });
}
init();
