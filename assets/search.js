/* 国語ことば辞典 — 検索が主役の画面。箱に入れた言葉を、その場で引く */
const DATA = window.KOKUGO_WORDS;
const KANJI = (window.KOKUGO_KANJI && window.KOKUGO_KANJI.kanji) || {};
const GRADE_COLORS = { 1: "var(--g1)", 2: "var(--g2)", 3: "var(--g3)", 4: "var(--g4)", 5: "var(--g5)", 6: "var(--g6)" };
const THEME_LABEL = Object.fromEntries(DATA.themes.map((t) => [t.id, t.label]));
const PAGE = 30;
const GEMINI_URL = "https://gemini.google.com/app";

const words = DATA.words.map((r) => ({
  id: r[0], hyoki: r[1], yomi: r[2], sortKey: r[3], row: r[4], grade: r[5], pos: r[6], theme: r[7],
  tags: r[8] ? r[8].split(",") : [], kgrade: r[9], imi: r[10], reibun: r[11], kanren: r[12], hyokiRuby: r[13], note: r[14],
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
function noteKanji(w) { const m = /「(.+?)」/.exec(w.note || ""); return m ? m[1] : ""; }

for (const w of words) {
  w.head = norm(w.hyoki + "|" + w.yomi + "|" + noteKanji(w));
  w.headExact = [norm(w.hyoki), norm(w.yomi), norm(noteKanji(w))].filter(Boolean);
  w.body = norm(w.imi.map(stripRuby).join("|") + "|" + w.imi.map(rubyReadings).join("|") + "|" + w.reibun.map(stripRuby).join("|") + "|" + w.kanren.join("|"));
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
  return { term, mode, hits: exact.concat(prefix, inHead, inBody), kanji, counts: { exact: exact.length, prefix: prefix.length, body: inBody.length } };
}

/* ===== 表示 ===== */
const state = { raw: "", shown: PAGE, openIds: new Set(), askKind: new Map(), closedFirst: false };

function gradeWord(g) { return `${g}年`; }

function kanjiChips(hyoki) {
  const seen = new Set(); const out = [];
  for (const ch of hyoki) {
    if (!/[一-鿿]/.test(ch) || seen.has(ch)) continue;
    seen.add(ch);
    const k = KANJI[ch];
    out.push(k ? `<button type="button" data-q="${ch}">${ch}<span class="g">${k.g}年</span></button>` : `<button type="button" data-q="${ch}">${ch}<span class="g">中学校以上</span></button>`);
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
      ${w.reibun[i] ? `<p class="rei">${rubyHtml(w.reibun[i])}</p>` : ""}
    </div>`).join("");
}

function hitHtml(w, open) {
  const kind = state.askKind.get(w.id) || "kuwashiku";
  const tags = w.tags.filter((t) => t !== "とくべつな読み方");
  return `
  <li class="hit ${open ? "open" : "brief"}" data-id="${w.id}" style="--grade-color:${GRADE_COLORS[w.grade]}">
    <div class="hit-head" data-toggle="${w.id}">
      <span class="word">${rubyHtml(w.hyokiRuby)}</span>
      ${toHira(w.hyoki) !== w.yomi && !/[一-鿿]/.test(w.hyoki) ? `<span class="yomi">${esc(w.yomi)}</span>` : ""}
      <span class="grade">${gradeWord(w.grade)}</span>
      <span class="pos">${esc(w.pos)}</span>
      ${w.note ? `<span class="note">${rubyHtml(w.note)}</span>` : ""}
    </div>
    ${senseHtml(w)}
    ${!open ? `<button type="button" class="open-more" data-toggle="${w.id}">${w.imi.length > 1 ? `意味が${w.imi.length}つ・` : ""}関連する言葉・Geminiに聞く</button>` : ""}
    <div class="detail">
      <dl>
        ${w.kanren.length ? `<div class="row"><dt>関連する言葉</dt><dd class="chips">${w.kanren.map((k) => `<button type="button" data-q="${esc(k)}">${esc(k)}</button>`).join("")}</dd></div>` : ""}
        ${/[一-鿿]/.test(w.hyoki) ? `<div class="row"><dt>使われている漢字</dt><dd class="chips">${kanjiChips(w.hyoki)}</dd></div>` : ""}
        ${tags.length || w.theme ? `<div class="row"><dt>なかま</dt><dd class="chips">${w.theme ? `<a href="ichiran.html?theme=${esc(w.theme)}">${esc(THEME_LABEL[w.theme] || "")}</a>` : ""}${tags.map((t) => `<a href="ichiran.html?subject=${encodeURIComponent(t)}">${esc(t)}</a>`).join("")}</dd></div>` : ""}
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
    </div>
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

let lastResult = null;
function render() {
  const body = document.body;
  const results = document.querySelector("#results");
  const raw = state.raw;
  document.querySelector("#clearQuery").hidden = !raw;
  if (!raw.trim()) {
    body.classList.remove("has-query");
    results.hidden = true;
    lastResult = null;
    return;
  }
  body.classList.add("has-query");
  results.hidden = false;
  const r = search(raw);
  lastResult = r;
  const line = document.querySelector("#resultLine");
  const hits = r.hits;
  const parts = [];
  if (r.term !== raw.trim()) parts.push(`「${esc(r.term)}」で引きました`);
  if (r.mode) parts.push(`${r.mode}は「関連する言葉」を見てください`);
  parts.push(hits.length ? `${hits.length.toLocaleString("ja-JP")}語` : "");
  line.innerHTML = parts.filter(Boolean).join("　");
  document.querySelector("#kanjiSlot").innerHTML = r.kanji ? kanjiCardHtml(r.kanji) : "";
  const shown = hits.slice(0, state.shown);
  const ol = document.querySelector("#hits");
  ol.innerHTML = shown.map((w, i) => hitHtml(w, (i === 0 && !state.closedFirst) || state.openIds.has(w.id))).join("");
  const rest = hits.length - shown.length;
  const more = document.querySelector("#more");
  more.hidden = rest <= 0;
  if (rest > 0) more.textContent = `つづきを見る（あと${rest.toLocaleString("ja-JP")}語）`;
  document.querySelector("#none").hidden = hits.length > 0 || !!r.kanji;
}

function setQuery(raw, { pushHash = true, focus = false } = {}) {
  state.raw = raw;
  state.shown = PAGE;
  state.openIds = new Set();
  state.closedFirst = false;
  const input = document.querySelector("#q");
  if (input.value !== raw) input.value = raw;
  render();
  if (pushHash) history.replaceState(null, "", raw.trim() ? "#q=" + encodeURIComponent(raw.trim()) : location.pathname);
  if (focus) input.focus();
  window.scrollTo({ top: 0 });
}

function openWord(id) {
  const w = byId.get(id);
  if (!w) return;
  state.raw = w.hyoki;
  state.shown = PAGE;
  state.openIds = new Set([id]);
  document.querySelector("#q").value = w.hyoki;
  render();
  /* 同じ見出しが複数あるときは、指定された語を先頭に */
  const ol = document.querySelector("#hits");
  const li = ol.querySelector(`.hit[data-id="${CSS.escape(id)}"]`);
  if (li && li !== ol.firstElementChild) ol.prepend(li);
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
  document.querySelector("#searchForm").addEventListener("submit", (e) => { e.preventDefault(); setQuery(input.value); input.blur(); });
  document.querySelector("#clearQuery").addEventListener("click", () => setQuery("", { focus: true }));
  document.querySelector("#tries").addEventListener("click", (e) => {
    const b = e.target.closest("[data-try]"); if (b) setQuery(b.dataset.try);
  });
  document.querySelector("#more").addEventListener("click", () => { state.shown += PAGE * 2; render(); });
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
    if (q) { setQuery(q.dataset.q, { focus: false }); return; }
    const op = t.closest("[data-open]");
    if (op) { openWord(op.dataset.open); return; }
    const kind = t.closest("[data-kind]");
    if (kind) {
      const id = kind.closest("[data-ask]").dataset.ask;
      state.askKind.set(id, kind.dataset.kind);
      state.openIds.add(id);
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
    const tg = t.closest("[data-toggle]");
    if (tg) {
      const id = tg.dataset.toggle;
      const li = tg.closest(".hit");
      if (li.classList.contains("open")) {
        state.openIds.delete(id);
        if (li === li.parentElement.firstElementChild) state.closedFirst = true;
        li.classList.remove("open"); li.classList.add("brief");
      } else {
        state.openIds.add(id);
        if (li === li.parentElement.firstElementChild) state.closedFirst = false;
        li.classList.add("open"); li.classList.remove("brief");
      }
      return;
    }
  });

  window.addEventListener("hashchange", openFromHash);
  openFromHash();
  if (!state.raw) input.focus({ preventScroll: true });
}
init();
