/* デジタル国語辞典 — サイト全体の設定（フォームのURLはここだけ直せばよい）
   フォームは tools/make_form.gs（Google Apps Script）で作る。作ると実行ログに
   「viewform の URL」と「entry.〜 の番号」が出るので、その2つをここに写す。 */
window.KOKUGO_CONFIG = {
  /* まちがい・追加してほしい言葉を送るフォーム（Google フォームの viewform の URL）。空なら導線を出さない */
  formUrl: "https://docs.google.com/forms/d/e/1FAIpQLSc-96d9NGeZX9j5l0fe6kabngN-2O575Ai0YeQ1cPb99XG1DQ/viewform",
  /* 事前入力（あれば）。フォームの「言葉」の欄の entry 番号（例 "entry.123456789"）。空なら事前入力しない */
  formWordEntry: "entry.1952951026",
  /* 「種類」の欄の entry 番号と、選択肢の文言（make_form.gs が作る選択肢と同じにする） */
  formKindEntry: "entry.1625001947",
  kindFix: "意味・例文・読みがちがう",
  kindAdd: "足りない言葉がある",
};

/* フォームへのリンクを作る。kind は "fix"（まちがい）か "add"（足りない言葉）。word を渡すと「言葉」の欄に入れて開く */
window.KOKUGO_FORM = {
  link(kind, word) {
    const c = window.KOKUGO_CONFIG;
    if (!c.formUrl) return "";
    const p = new URLSearchParams();
    if (c.formKindEntry) p.set(c.formKindEntry, kind === "add" ? c.kindAdd : c.kindFix);
    if (c.formWordEntry && word) p.set(c.formWordEntry, word);
    const q = p.toString();
    return q ? c.formUrl + (c.formUrl.includes("?") ? "&" : "?") + "usp=pp_url&" + q : c.formUrl;
  },
  /* ページの中の <a data-form="fix|add"> に URL を入れる（URLが空なら隠す） */
  apply(root) {
    (root || document).querySelectorAll("a[data-form]").forEach((a) => {
      const href = this.link(a.dataset.form, a.dataset.word || "");
      if (href) { a.href = href; a.target = "_blank"; a.rel = "noopener"; a.hidden = false; }
      else { a.hidden = true; const s = a.previousElementSibling; if (s && s.classList && s.classList.contains("sep")) s.hidden = true; }
    });
  },
};
document.addEventListener("DOMContentLoaded", () => window.KOKUGO_FORM.apply());
