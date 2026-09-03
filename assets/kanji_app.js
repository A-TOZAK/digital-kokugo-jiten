/* 学年別漢字表（付録） */
const KD = window.KOKUGO_KANJI;
const GRADE_COLORS = { 1: "var(--g1)", 2: "var(--g2)", 3: "var(--g3)", 4: "var(--g4)", 5: "var(--g5)", 6: "var(--g6)" };
const GRADE_NOTE = { 1: "80字", 2: "160字", 3: "200字", 4: "202字", 5: "193字", 6: "191字" };

const list = [];
for (let g = 1; g <= 6; g++) {
  KD.grades[String(g)].forEach((k, i) => list.push({ k, g, order: i, ...KD.kanji[k] }));
}

function toHira(s) {
  return String(s || "").replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
}
function escapeHtml(value) {
  return String(value ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function rubyHtml(s) {
  return escapeHtml(s).replace(/([一-鿿々〆]+)\{([^}]*)\}/g, (m, k, y) => (y ? `<ruby>${k}<rt>${y}</rt></ruby>` : k));
}
for (const e of list) {
  e.hay = toHira([e.k, ...e.on, ...e.kun, ...e.onHi, ...e.kunHi, ...(e.tk || []).map((t) => t.w + t.r)].join("|"));
}

const state = { grade: "all", query: "", sort: "haito" };

function filtered() {
  const q = toHira(state.query.trim());
  let out = list.filter((e) => (state.grade === "all" || String(e.g) === state.grade) && (!q || e.hay.includes(q)));
  if (state.sort === "strokes") out = out.slice().sort((a, b) => (a.s - b.s) || (a.g - b.g) || (a.order - b.order));
  return out;
}

function render() {
  const items = filtered();
  document.querySelector("#kanjiCount").textContent = items.length.toLocaleString("ja-JP");
  document.querySelector("#kanjiEmpty").hidden = items.length !== 0;
  document.querySelector("#gradeNote").textContent = state.grade === "all" ? "1〜6年・1026字" : `${state.grade}年で習う漢字（${GRADE_NOTE[state.grade]}）`;
  document.querySelector("#kanjiGrid").innerHTML = items.map((e) => {
    const y = [e.on[0], e.kun[0]].filter(Boolean).join("・");
    return `<button class="kanji-tile" type="button" data-k="${e.k}" style="--grade-color:${GRADE_COLORS[e.g]}" aria-label="${e.k}">
      <span class="k">${e.k}</span><span class="y">${escapeHtml(y)}</span><span class="s">${e.g}年・${e.s}画</span>
    </button>`;
  }).join("");
}

function wordsUsing(k) {
  const W = window.KOKUGO_WORDS;
  if (!W) return [];
  const hits = [];
  for (const r of W.words) {
    if (r[1].includes(k)) hits.push({ id: r[0], hyoki: r[1], yomi: r[2], grade: r[5], hyokiRuby: r[13], sortKey: r[3] });
  }
  hits.sort((a, b) => (a.grade - b.grade) || (a.sortKey < b.sortKey ? -1 : 1));
  return hits;
}

function openKanji(k, pushHash = true) {
  const e = KD.kanji[k];
  if (!e) return;
  const uses = wordsUsing(k);
  const shown = uses.slice(0, 30);
  document.querySelector("#kanjiDialogContent").innerHTML = `
    <div class="dialog-title" style="--grade-color:${GRADE_COLORS[e.g]}">
      <p class="dialog-meta">${e.g}年で習う漢字</p>
    </div>
    <div class="kanji-hero">
      <div class="big">${k}</div>
      <div class="facts">
        <p><span class="label">音読み</span><span class="yomi">${e.on.length ? escapeHtml(e.on.join("・")) : "—"}</span></p>
        <p><span class="label">訓読み</span><span class="yomi">${e.kun.length ? escapeHtml(e.kun.join("・")) : "—"}</span></p>
        ${(e.onHi.length || e.kunHi.length) ? `<p class="hi"><span class="label">中学校・高校で習う読み</span>${escapeHtml([...e.onHi, ...e.kunHi].join("・"))}</p>` : ""}
        ${(e.tk && e.tk.length) ? `<p class="hi"><span class="label">とくべつな読み方</span>${e.tk.map((t) => `<ruby>${escapeHtml(t.w)}<rt>${escapeHtml(t.r)}</rt></ruby>`).join("　")}</p>` : ""}
        <p><span class="label">画数</span>${e.s}画　<span class="label">部首</span>${escapeHtml(e.rad)}（${escapeHtml(e.radName)}）</p>
      </div>
    </div>
    <dl class="term-detail">
      <dt>この漢字を使う言葉</dt>
      <dd>${shown.length ? `<span class="related-buttons">${shown.map((w) => `<a class="kanji-chip" href="./#w=${encodeURIComponent(w.id)}"><span>${rubyHtml(w.hyokiRuby)}</span><span class="g">${w.grade}年</span></a>`).join("")}</span>${uses.length > shown.length ? `<p style="font-size:.85rem;color:var(--ink-soft);margin-top:6px">ほか${uses.length - shown.length}語（<a href="./#q=${encodeURIComponent(k)}">辞典でさがす</a>）</p>` : ""}` : `<span style="color:var(--ink-soft)">辞典にはまだ載っていません。</span>`}</dd>
    </dl>
    <div class="dialog-foot">
      <span>読み方は文科省の割り振り表・画数と部首はKANJIDIC2による</span>
    </div>
  `;
  const dialog = document.querySelector("#kanjiDialog");
  if (typeof dialog.showModal === "function" && !dialog.open) dialog.showModal();
  dialog.querySelector(".dialog-body").scrollTop = 0;
  if (pushHash) history.replaceState(null, "", "#" + encodeURIComponent(k));
}

function closeKanji() {
  const dialog = document.querySelector("#kanjiDialog");
  if (dialog.open) dialog.close();
  if (location.hash) history.replaceState(null, "", location.pathname + location.search);
}

function renderTokubetsu() {
  document.querySelector("#tokubetsuList").innerHTML = KD.tokubetsu.map((t) =>
    `<li><ruby>${escapeHtml(t.w)}<rt>${escapeHtml(t.r)}</rt></ruby>${t.v && t.v.length ? `（${t.v.map((v) => escapeHtml(v)).join("・")}）` : ""}</li>`
  ).join("");
}

function setActive(attr, value) {
  document.querySelectorAll(`[${attr}]`).forEach((b) => b.classList.toggle("active", b.getAttribute(attr) === value));
}

function attach() {
  document.body.addEventListener("click", (event) => {
    const tile = event.target.closest(".kanji-tile");
    if (tile) { openKanji(tile.dataset.k); return; }
    const g = event.target.closest("[data-grade]");
    if (g) { state.grade = g.dataset.grade; setActive("data-grade", state.grade); render(); return; }
    const s = event.target.closest("[data-sort]");
    if (s) { state.sort = s.dataset.sort; setActive("data-sort", state.sort); render(); return; }
  });
  document.querySelector("#kanjiSearch").addEventListener("input", (e) => { state.query = e.target.value; render(); });
  document.querySelector("#closeKanjiDialog").addEventListener("click", closeKanji);
  const dialog = document.querySelector("#kanjiDialog");
  dialog.addEventListener("click", (event) => { if (event.target === dialog) closeKanji(); });
  window.addEventListener("hashchange", openFromHash);
}

function openFromHash() {
  const h = decodeURIComponent(location.hash || "").slice(1);
  if (h && KD.kanji[h]) {
    const e = KD.kanji[h];
    if (state.grade !== "all" && String(e.g) !== state.grade) { state.grade = "all"; setActive("data-grade", "all"); render(); }
    openKanji(h, false);
  }
}

render();
renderTokubetsu();
attach();
openFromHash();
