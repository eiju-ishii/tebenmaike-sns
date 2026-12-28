# ビジネス富屋旅館の投稿（Instagram と Facebook）

「食べんまいけ」の日替わり・随時投稿とは別の仕組みです。お互いのファイルには影響しません。

## 投稿のしかた

1. `ryokan/posts/日付-名前/` に、画像（`01.jpg`、`02.jpg`…。1〜10枚）と投稿文（`caption.txt`）を置く
2. `ryokan/next.txt` に、そのフォルダの名前を書く
3. 「Actions」タブ →「富屋旅館：Instagram と Facebook に投稿する」→「Run workflow」で「本当に投稿する」にチェックを入れて実行する

チェックを入れずに実行すると、投稿せずに接続と内容の確認だけを行います。
同じ投稿文がすでに出ている場所には投稿しないので、片方だけ失敗したときは、もう一度実行すれば残りだけ投稿されます。

## Secrets

`RYOKAN_META_TOKEN` に、旅館の Facebook ページと Instagram を使えるトークンを登録します。
登録がないときは、食べんまいけ用の `IG_ACCESS_TOKEN` で旅館のページが見えるかを試します。
投稿先は名前に「富屋」が入る Facebook ページと、そのページにつながった Instagram に限っています。

必要な権限: `pages_show_list` `pages_read_engagement` `pages_manage_posts` `instagram_basic` `instagram_content_publish`

このリポジトリは公開されています。トークン、お客さまの情報、公開前に見られて困る写真は置かないでください。
