/* デジタル国語辞典 — 一覧・検索・しぼりこみ・詳細ダイアログ */
const DATA = window.KOKUGO_WORDS;
const KANJI = (window.KOKUGO_KANJI && window.KOKUGO_KANJI.kanji) || {};
const KANJI_CHU = (window.KOKUGO_KANJI && window.KOKUGO_KANJI.chu) || {};
const GRADE_COLORS = { 1: "var(--g1)", 2: "var(--g2)", 3: "var(--g3)", 4: "var(--g4)", 5: "var(--g5)", 6: "var(--g6)" };
const THEME_LABEL = Object.fromEntries(DATA.themes.map((t) => [t.id, t.label]));
const PAGE_SIZE = 60;

/* 行の並び（データの sortKey・row は build_wordlist.py が作る） */
const KANA_ROWS = ["あ", "か", "さ", "た", "な", "は", "ま", "や", "ら", "わ"];

/* データを扱いやすい形に */
const words = DATA.words.map((r) => ({
  id: r[0], hyoki: r[1], yomi: r[2], sortKey: r[3], row: r[4], grade: r[5], pos: r[6], theme: r[7],
  tags: r[8] ? r[8].split(",") : [], kgrade: r[9], imi: r[10], reibun: r[11], kanren: r[12], hyokiRuby: r[13], note: r[14], yurai: r[16] || "",
}));
words.sort((a, b) => (a.sortKey < b.sortKey ? -1 : a.sortKey > b.sortKey ? 1 : 0));
const byId = new Map(words.map((w) => [w.id, w]));
const byHyoki = new Map();
for (const w of words) {
  if (!byHyoki.has(w.hyoki)) byHyoki.set(w.hyoki, []);
  byHyoki.get(w.hyoki).push(w);
}

function toHira(s) {
  return String(s || "").replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
}
function stripRuby(s) {
  return String(s || "").replace(/\{[^}]*\}/g, "");
}
function normalizeText(value) {
  return toHira(String(value || "")).toLowerCase().replace(/\s+/g, "");
}
function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}
/* 「漢字{よみ}」を <ruby> に */
function rubyHtml(s) {
  const esc = escapeHtml(s);
  return esc.replace(/([一-鿿々〆]+)\{([^}]*)\}/g, (m, k, y) => (y ? `<ruby>${k}<rt>${y}</rt></ruby>` : k));
}
/* ルビの読みだけを取り出す（検索用） */
function rubyReadings(s) {
  const out = [];
  String(s || "").replace(/\{([^}]*)\}/g, (m, y) => { out.push(y); return m; });
  return out.join("");
}

for (const w of words) {
  w.hay = normalizeText([
    w.hyoki, w.yomi, w.note, w.tags.join(""),
    w.imi.map(stripRuby).join(""), w.imi.map(rubyReadings).join(""),
    w.reibun.map(stripRuby).join(""), w.kanren.join(""),
  ].join("|"));
  w.head = normalizeText(w.hyoki + "|" + w.yomi + "|" + stripRuby(w.note));
}

const state = { query: "", grade: "all", kanaRow: "all", subject: "all", theme: "all", pos: "all", visibleCount: PAGE_SIZE };

function getFilteredTerms() {
  const q = normalizeText(state.query);
  const list = words.filter((w) =>
    (state.grade === "all" || String(w.grade) === state.grade) &&
    (state.kanaRow === "all" || w.row === state.kanaRow) &&
    (state.subject === "all" || w.tags.includes(state.subject)) &&
    (state.theme === "all" || w.theme === state.theme) &&
    (state.pos === "all" || w.pos === state.pos) &&
    (!q || w.hay.includes(q))
  );
  if (!q) return list;
  /* 見出し・読みに当たる語を先に、そのあと意味や例文に当たる語 */
  const head = [], body = [];
  for (const w of list) (w.head.includes(q) ? head : body).push(w);
  head.sort((a, b) => {
    const sa = a.head.startsWith(q) ? 0 : 1, sb = b.head.startsWith(q) ? 0 : 1;
    return sa - sb;
  });
  return head.concat(body);
}

function markHtml(w) {
  const marks = [];
  for (const t of w.tags) {
    if (t === "考える言葉") marks.push(`<span class="mark think">考える言葉</span>`);
    else if (t === "とくべつな読み方") marks.push(`<span class="mark">とくべつな読み方</span>`);
    else marks.push(`<span class="mark">${escapeHtml(t)}</span>`);
  }
  return marks.slice(0, 3).join("");
}

function renderCards() {
  const filtered = getFilteredTerms();
  const grid = document.querySelector("#termGrid");
  document.querySelector("#resultCount").textContent = filtered.length.toLocaleString("ja-JP");
  document.querySelector("#emptyState").hidden = filtered.length !== 0;
  const visible = filtered.slice(0, state.visibleCount);
  const rest = filtered.length - visible.length;
  grid.innerHTML = visible.map((w) => `
    <button class="term-card" data-term-id="${w.id}" type="button" style="--grade-color:${GRADE_COLORS[w.grade]}">
      <span class="grade-label" title="ことばの学年の目安（漢字の学年ではありません）">ことば${w.grade}年</span>
      <span class="term-name">${rubyHtml(w.hyokiRuby)}</span>
      ${(toHira(w.hyoki) !== w.yomi || w.note) ? `<span class="reading">${toHira(w.hyoki) !== w.yomi ? escapeHtml(w.yomi) : ""}${w.note ? (toHira(w.hyoki) !== w.yomi ? "　" : "") + escapeHtml(stripRuby(w.note)) : ""}</span>` : ""}
      <span class="meaning">${escapeHtml(stripRuby(w.imi[0] || ""))}</span>
      ${w.tags.length ? `<span class="marks">${markHtml(w)}</span>` : ""}
    </button>
  `).join("");
  const moreButton = document.querySelector("#showMore");
  moreButton.hidden = rest <= 0;
  if (rest > 0) moreButton.textContent = `つづきを見る（あと${rest.toLocaleString("ja-JP")}語）`;
}

function kanjiChips(hyoki) {
  const seen = new Set();
  const chips = [];
  for (const ch of hyoki) {
    if (!/[一-鿿]/.test(ch) || seen.has(ch)) continue;
    seen.add(ch);
    const k = KANJI[ch];
    if (k) chips.push(`<a class="kanji-chip" href="kanji.html#${encodeURIComponent(ch)}"><span class="k">${ch}</span><span class="g">${k.g}年</span></a>`);
    else chips.push(`<a class="kanji-chip" href="./#q=${encodeURIComponent(ch)}"><span class="k">${ch}</span><span class="g">${KANJI_CHU[ch] ? "中学校" : "常用漢字外"}</span></a>`);
  }
  return chips.join("");
}

function openTerm(termId, pushHash = true) {
  const w = byId.get(termId);
  if (!w) return;
  const dialog = document.querySelector("#termDialog");
  const tags = w.tags.filter((t) => t !== "考える言葉" && t !== "とくべつな読み方");
  document.querySelector("#dialogContent").innerHTML = `
    <div class="dialog-title" style="--grade-color:${GRADE_COLORS[w.grade]}">
      <p class="dialog-meta">ことばの学年の目安 ${w.grade}年 ／ ${escapeHtml(w.pos)} ／ ${escapeHtml(THEME_LABEL[w.theme] || "")}</p>
      <h2>${rubyHtml(w.hyokiRuby)}</h2>
      ${(toHira(w.hyoki) !== w.yomi || w.note) ? `<p class="reading">${toHira(w.hyoki) !== w.yomi ? escapeHtml(w.yomi) : ""}${w.note ? `<span class="note">${rubyHtml(w.note)}</span>` : ""}</p>` : ""}
    </div>
    <ol class="senses">
      ${w.imi.map((s, i) => `
        <li class="sense">
          <span class="num">${w.imi.length > 1 ? "①②③④⑤"[i] : "●"}</span>
          <p class="imi">${rubyHtml(s)}</p>
          ${w.reibun[i] ? `<p class="rei">${rubyHtml(w.reibun[i])}</p>` : ""}
        </li>`).join("")}
    </ol>
    ${w.yurai ? `<div class="yurai"><span class="lab">もとになった話</span><p>${rubyHtml(w.yurai)}</p></div>` : ""}
    <dl class="term-detail">
      ${w.kanren.length ? `
      <dt>関連する言葉</dt>
      <dd><span class="related-buttons">${w.kanren.map((k) => `<button type="button" data-related="${escapeHtml(k)}">${escapeHtml(k)}</button>`).join("")}</span></dd>` : ""}
      ${/[一-鿿]/.test(w.hyoki) ? `
      <dt>使われている漢字</dt>
      <dd><span class="related-buttons">${kanjiChips(w.hyoki)}</span></dd>` : ""}
      ${w.tags.length ? `
      <dt>タグ</dt>
      <dd><span class="related-buttons">${w.tags.map((t) => `<button type="button" data-subject="${escapeHtml(t)}">${escapeHtml(t)}</button>`).join("")}</span></dd>` : ""}
    </dl>
    <div class="dialog-foot">
      <span>意味・例文は自作。ふりがなは機械付け。学年は目安。</span>
      ${window.KOKUGO_FORM && window.KOKUGO_FORM.link("fix", w.hyoki) ? `<a href="${escapeHtml(window.KOKUGO_FORM.link("fix", w.hyoki))}" target="_blank" rel="noopener">まちがいを見つけたら教える</a>` : ""}
    </div>
  `;
  if (typeof dialog.showModal === "function" && !dialog.open) dialog.showModal();
  dialog.querySelector(".dialog-body").scrollTop = 0;
  if (pushHash) history.replaceState(null, "", "#w=" + encodeURIComponent(termId));
}

function closeDialog() {
  const dialog = document.querySelector("#termDialog");
  if (dialog.open) dialog.close();
  if (location.hash.startsWith("#w=")) history.replaceState(null, "", location.pathname + location.search);
}

function renderKanaFilter() {
  const rows = ["all", ...KANA_ROWS];
  document.querySelector("#kanaFilter").innerHTML = rows.map((row) => `
    <button class="chip ${row === "all" ? "active" : ""}" data-filter-kind="kanaRow" data-filter-value="${row}">${row === "all" ? "全" : row}</button>
  `).join("");
}

function countBy(fn) {
  const m = new Map();
  for (const w of words) for (const k of fn(w)) m.set(k, (m.get(k) || 0) + 1);
  return m;
}

function renderSubjectFilter() {
  const counts = countBy((w) => w.tags);
  const parts = [`<button class="tag-button active" data-filter-kind="subject" data-filter-value="all">すべての言葉</button>`];
  for (const s of DATA.subjects) {
    if (!counts.get(s)) continue;
    parts.push(`<button class="tag-button" data-filter-kind="subject" data-filter-value="${escapeHtml(s)}">${escapeHtml(s)}<span class="count">${counts.get(s)}</span></button>`);
  }
  document.querySelector("#subjectFilter").innerHTML = parts.join("");
}

function renderThemeFilter() {
  const counts = countBy((w) => [w.theme]);
  document.querySelector("#themeFilter").innerHTML = [
    `<button class="tag-button active" data-filter-kind="theme" data-filter-value="all">すべて</button>`,
    ...DATA.themes.filter((t) => counts.get(t.id)).map((t) => `
      <button class="tag-button" data-filter-kind="theme" data-filter-value="${t.id}">${escapeHtml(t.label)}<span class="count">${counts.get(t.id)}</span></button>`),
  ].join("");
}

function renderPosFilter() {
  const counts = countBy((w) => [w.pos]);
  document.querySelector("#posFilter").innerHTML = [
    `<button class="tag-button active" data-filter-kind="pos" data-filter-value="all">すべて</button>`,
    ...DATA.pos.filter((p) => counts.get(p)).map((p) => `
      <button class="tag-button" data-filter-kind="pos" data-filter-value="${escapeHtml(p)}">${escapeHtml(p)}<span class="count">${counts.get(p)}</span></button>`),
  ].join("");
}

function setActiveButtons(kind, value) {
  document.querySelectorAll(`[data-filter-kind="${kind}"]`).forEach((button) => {
    button.classList.toggle("active", button.dataset.filterValue === value);
  });
}

function setFilter(kind, value) {
  state[kind] = value;
  state.visibleCount = PAGE_SIZE;
  setActiveButtons(kind, value);
  renderCards();
}

function resetAll() {
  state.query = ""; state.grade = "all"; state.kanaRow = "all"; state.subject = "all"; state.theme = "all"; state.pos = "all";
  state.visibleCount = PAGE_SIZE;
  document.querySelector("#searchInput").value = "";
  ["grade", "kanaRow", "subject", "theme", "pos"].forEach((kind) => setActiveButtons(kind, "all"));
  renderCards();
}

function renderEdition() {
  document.querySelectorAll("[data-edition-label]").forEach((item) => { item.textContent = DATA.config.editionLabel; });
  const fc = document.querySelector("#footCount");
  if (fc) fc.textContent = words.length.toLocaleString("ja-JP");
}

function setupRubyToggle() {
  const toggle = document.querySelector("#rubyToggle");
  let saved = null;
  try { saved = localStorage.getItem("kokugo-ruby"); } catch (e) { saved = null; }
  if (saved === "off") { toggle.checked = false; document.body.classList.add("no-ruby"); }
  toggle.addEventListener("change", () => {
    document.body.classList.toggle("no-ruby", !toggle.checked);
    try { localStorage.setItem("kokugo-ruby", toggle.checked ? "on" : "off"); } catch (e) { /* 保存できなくてもよい */ }
  });
}

function attachEvents() {
  document.body.addEventListener("click", (event) => {
    const related = event.target.closest("[data-related]");
    if (related) {
      const hits = byHyoki.get(related.dataset.related);
      if (hits && hits.length === 1) { openTerm(hits[0].id); return; }
      closeDialog();
      state.query = related.dataset.related;
      document.querySelector("#searchInput").value = state.query;
      state.visibleCount = PAGE_SIZE;
      renderCards();
      window.scrollTo({ top: 0 });
      return;
    }
    const subj = event.target.closest("[data-subject]");
    if (subj) {
      closeDialog();
      resetAll();
      setFilter("subject", subj.dataset.subject);
      window.scrollTo({ top: 0 });
      return;
    }
    const card = event.target.closest(".term-card");
    if (card) { openTerm(card.dataset.termId); return; }
    const button = event.target.closest("[data-filter-kind]");
    if (!button) return;
    setFilter(button.dataset.filterKind, button.dataset.filterValue);
  });

  document.querySelector("#searchInput").addEventListener("input", (event) => {
    state.query = event.target.value;
    state.visibleCount = PAGE_SIZE;
    renderCards();
  });
  document.querySelector("#showMore").addEventListener("click", () => {
    state.visibleCount += PAGE_SIZE * 2;
    renderCards();
  });
  document.querySelector("#resetFilters").addEventListener("click", resetAll);
  document.querySelector("#closeDialog").addEventListener("click", closeDialog);
  const dialog = document.querySelector("#termDialog");
  dialog.addEventListener("click", (event) => { if (event.target === dialog) closeDialog(); });
  dialog.addEventListener("close", () => { if (location.hash.startsWith("#w=")) history.replaceState(null, "", location.pathname + location.search); });
  window.addEventListener("hashchange", openFromHash);
}

function openFromHash() {
  const h = decodeURIComponent(location.hash || "");
  if (h.startsWith("#w=")) openTerm(h.slice(3), false);
  else if (h.startsWith("#q=")) {
    state.query = h.slice(3);
    document.querySelector("#searchInput").value = state.query;
    renderCards();
  }
}

function setupMobilePanels() {
  if (window.matchMedia("(max-width: 860px)").matches) {
    document.querySelector("#kanaBlock").removeAttribute("open");
    document.querySelector("#subjectBlock").removeAttribute("open");
  }
}

function init() {
  renderEdition();
  renderKanaFilter();
  renderSubjectFilter();
  renderThemeFilter();
  renderPosFilter();
  setupRubyToggle();
  attachEvents();
  setupMobilePanels();
  renderCards();
  const params = new URLSearchParams(location.search);
if (params.get("theme")) setFilter("theme", params.get("theme"));
if (params.get("subject")) setFilter("subject", params.get("subject"));
if (params.get("grade")) setFilter("grade", params.get("grade"));
openFromHash();
}

init();
