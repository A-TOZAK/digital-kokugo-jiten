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

const MEXT_HAITO = "https://www.mext.go.jp/content/20230120-mxt_kyoiku02-100002604_01.pdf#page=44";
const MEXT_ONKUN = "https://www.mext.go.jp/a_menu/shotou/new-cs/1385768.htm";
const WORD_BY_ID = new Map(((window.KOKUGO_WORDS && window.KOKUGO_WORDS.words) || []).map((r) => [r[0], { id: r[0], hyoki: r[1], hyokiRuby: r[13] }]));

/* 読みごとに、その読みを使う言葉（辞典へのリンク）。言葉の学年の目安は出さない（漢字の学年と取りちがえるため） */
function readingList(e, list) {
  if (!list.length) return "—";
  return list.map((r) => {
    const ids = ((e.ex || {})[r] || []).filter((id) => WORD_BY_ID.has(id));
    const rest = ((e.exn || {})[r] || 0) - ids.length;
    return `<span class="reading-item"><span class="yomi">${escapeHtml(r)}</span>${ids.length ? `<span class="reading-words">${ids.map((id) => `<a href="./#w=${encodeURIComponent(id)}">${rubyHtml(WORD_BY_ID.get(id).hyokiRuby)}</a>`).join("")}${rest > 0 ? `<span class="rest">ほか${rest}語</span>` : ""}</span>` : ""}</span>`;
  }).join("");
}

function openKanji(k, pushHash = true) {
  const e = KD.kanji[k];
  if (!e) return;
  const hi = [...e.onHi, ...e.kunHi];
  document.querySelector("#kanjiDialogContent").innerHTML = `
    <div class="dialog-title" style="--grade-color:${GRADE_COLORS[e.g]}">
      <p class="dialog-meta">${e.g}年で習う漢字</p>
    </div>
    <div class="kanji-hero">
      <div class="big">${k}</div>
      <div class="facts">
        <p><span class="label">画数</span>${e.s}画　<span class="label">部首</span>${escapeHtml(e.rad)}（${escapeHtml(e.radName)}）</p>
      </div>
    </div>
    <dl class="term-detail readings">
      <dt>音読み</dt><dd>${readingList(e, e.on)}</dd>
      <dt>訓読み</dt><dd>${readingList(e, e.kun)}</dd>
      ${(e.tk && e.tk.length) ? `<dt>とくべつな読み方</dt><dd>${e.tk.map((t) => `<ruby>${escapeHtml(t.w)}<rt>${escapeHtml(t.r)}</rt></ruby>`).join("　")}</dd>` : ""}
      ${hi.length ? `<dt>中学校以上で習う読み</dt><dd class="hi">${readingList(e, hi)}</dd>` : ""}
    </dl>
    <p style="margin-top:10px"><a href="./#q=${encodeURIComponent(k)}">この漢字を使う言葉を辞典でさがす</a></p>
    <div class="dialog-foot">
      <span>学年と読み方は文部科学省の<a href="${MEXT_HAITO}" target="_blank" rel="noopener">学年別漢字配当表</a>と<a href="${MEXT_ONKUN}" target="_blank" rel="noopener">音訓の割り振り表</a>による。画数と部首はKANJIDIC2による</span>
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
