/**
 * デジタル国語辞典「まちがい・足りない言葉を送る」フォームを作る Google Apps Script。
 *
 * 使い方（5分）
 *  1. https://script.google.com/ を開き「新しいプロジェクト」→ このファイルの中身を貼る
 *  2. 上の関数名を makeKokugoJitenForm にして ▶ 実行（初回は Google フォームへのアクセスを許可する）
 *  3. 「実行ログ」に出る 3 行（viewform の URL／言葉の entry 番号／種類の entry 番号）を
 *     assets/config.js の formUrl / formWordEntry / formKindEntry に写す
 *  4. フォームは自分のドライブに「デジタル国語辞典 まちがい・足りない言葉」の名前でできる。
 *     回答は フォームの「回答」タブ → スプレッドシートのアイコンで表に出せる
 *
 * 学校で使う前提なので、メールアドレスは集めない・ログインも求めない設定にしてある。
 */
function makeKokugoJitenForm() {
  const form = FormApp.create('デジタル国語辞典 まちがい・足りない言葉');
  form.setTitle('デジタル国語辞典 まちがい・足りない言葉')
      .setDescription('意味や例文のまちがい、読みちがい、足りない言葉があれば教えてください。1つの言葉につき1回でお願いします。名前やメールアドレスは要りません。')
      .setCollectEmail(false)
      .setLimitOneResponsePerUser(false)
      .setProgressBar(false)
      .setConfirmationMessage('ありがとうございます。直したら、辞典の「第◯版」の番号が上がります。');
  // 「ログインしなくても答えられる」設定は、学校などの組織アカウントでだけ使える。
  // ふつうの Google アカウントでは「This operation is not supported」で止まるので、失敗しても先へ進む
  try { form.setRequireLogin(false); } catch (e) {}

  const word = form.addTextItem();
  word.setTitle('言葉').setHelpText('例：猿も木から落ちる').setRequired(true);

  const kind = form.addMultipleChoiceItem();
  kind.setTitle('種類').setRequired(true).setChoices([
    kind.createChoice('意味・例文・読みがちがう'),
    kind.createChoice('英語の説明がちがう'),
    kind.createChoice('もとになった話（由来）がちがう'),
    kind.createChoice('足りない言葉がある'),
    kind.createChoice('画面の不具合'),
    kind.createChoice('そのほか'),
  ]);

  const body = form.addParagraphTextItem();
  body.setTitle('くわしく').setHelpText('どこが、どうちがうか。足りない言葉なら、その言葉と、できれば意味も').setRequired(true);

  const who = form.addMultipleChoiceItem();
  who.setTitle('あなたは').setRequired(false).setChoices([
    who.createChoice('先生'),
    who.createChoice('小学生'),
    who.createChoice('おうちの人'),
    who.createChoice('そのほか'),
  ]);

  const grade = form.addMultipleChoiceItem();
  grade.setTitle('学年（小学生のときだけ）').setRequired(false).setChoices(
    ['1年', '2年', '3年', '4年', '5年', '6年'].map((g) => grade.createChoice(g))
  );

  const url = form.addTextItem();
  url.setTitle('見ていたページのURL（あれば）').setRequired(false);

  Logger.log('formUrl: ' + form.getPublishedUrl());
  Logger.log('formWordEntry: entry.' + word.getId());
  Logger.log('formKindEntry: entry.' + kind.getId());
  Logger.log('（編集用）' + form.getEditUrl());
}
