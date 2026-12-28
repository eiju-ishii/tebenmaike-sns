"""ビジネス富屋旅館の画像と投稿文を、Instagram と Facebook に投稿します。

環境変数
  META_TOKEN : GitHub の Secrets から渡されます（中身は表示しません）
  PUBLISH    : "true" のときだけ投稿します。それ以外は接続と内容の確認だけです
  IMAGE_BASE : 公開リポジトリの画像の場所（このフォルダに当たるURL）
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
BASE = os.environ.get("GRAPH_BASE", "https://graph.facebook.com/v27.0")
PAGE_KEYWORD = "富屋"
SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts",
    "instagram_basic",
    "instagram_content_publish",
]


class GraphError(Exception):
    pass


def call(method: str, path: str, token: str, params: dict | None = None, file: Path | None = None) -> dict:
    url, data = BASE + path, None
    headers = {"Authorization": f"Bearer {token}"}
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params or {})
    elif file:
        boundary = uuid.uuid4().hex
        parts = [
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
            for k, v in (params or {}).items()
        ]
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="source"; filename="photo.jpg"\r\n'
            "Content-Type: image/jpeg\r\n\r\n".encode() + file.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        )
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    else:
        data = urllib.parse.urlencode(params or {}).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        try:
            err = json.load(e).get("error", {})
        except Exception:
            err = {}
        raise GraphError(
            f"HTTP {e.code}: {err.get('message', '詳細不明')} (code={err.get('code')}, subcode={err.get('error_subcode')})"
        ) from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise GraphError(f"通信に失敗しました: {e}") from None


def check_token(token: str) -> list[str]:
    info = call("GET", "/debug_token", token, {"input_token": token}).get("data", {})
    if not info.get("is_valid"):
        sys.exit("トークンが無効です。作り直して登録し直してください。")
    missing = [s for s in SCOPES if s not in info.get("scopes", [])]
    expires = info.get("expires_at", 0)
    if expires:
        day = dt.datetime.fromtimestamp(expires, dt.timezone(dt.timedelta(hours=9))).date()
        print(f"::warning::このトークンは {day} に期限が切れます。")
    else:
        print("トークン: 有効（期限なし）")
    if missing:
        print("::error::トークンに足りない権限があります: " + ", ".join(missing))
    return missing


def find_accounts(token: str) -> tuple[dict, dict]:
    pages, params = [], {"fields": "name,access_token,instagram_business_account{id,username}", "limit": 100}
    while True:
        res = call("GET", "/me/accounts", token, params)
        pages += res.get("data", [])
        paging = res.get("paging", {})
        if not paging.get("next"):
            break
        params["after"] = paging["cursors"]["after"]
    hits = [p for p in pages if PAGE_KEYWORD in p.get("name", "")]
    if len(hits) != 1:
        sys.exit(f"名前に「{PAGE_KEYWORD}」が入る Facebook ページが {len(hits)} 件でした。1件のときだけ進めます。")
    page = hits[0]
    if not page.get("access_token"):
        sys.exit("Facebook ページに投稿する権限がありません。")
    print(f"::add-mask::{page['access_token']}")
    ig = page.get("instagram_business_account")
    if not ig:
        sys.exit("Facebook ページに Instagram のプロアカウントがつながっていません。")
    print(f"Facebook ページ: {page['name']}")
    print(f"Instagram: {ig.get('username')}")
    return page, ig


def load_post() -> tuple[str, list[Path], str] | None:
    lines = (HERE / "next.txt").read_text(encoding="utf-8").splitlines()
    names = [s.strip() for s in lines if s.strip() and not s.lstrip().startswith("#")]
    if not names:
        return None
    if len(names) > 1 or not re.fullmatch(r"[A-Za-z0-9_-]+", names[0]):
        sys.exit("next.txt には、フォルダの名前（半角の英数字・ハイフン）を1行だけ書いてください。")
    folder = HERE / "posts" / names[0]
    if not (folder / "caption.txt").is_file():
        sys.exit(f"投稿文がありません: posts/{names[0]}/caption.txt")
    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    if not caption or len(caption) > 2200:
        sys.exit(f"投稿文は1〜2200文字にしてください（今は{len(caption)}文字）。")
    images = sorted(folder.glob("*.jpg"))
    if not 1 <= len(images) <= 10:
        sys.exit(f"画像（.jpg）は1〜10枚にしてください（今は{len(images)}枚）。")
    for p in images:
        with Image.open(p) as im:
            kind, (w, h) = im.format, im.size
        if kind != "JPEG" or p.stat().st_size > 8_000_000 or not 0.8 <= w / h <= 1.91:
            sys.exit(f"{p.name} は使えません。8MB以下のJPEGで、縦横比は4:5〜1.91:1にしてください（{kind} {w}x{h}）。")
    return names[0], images, caption


def same_text(a: str | None, b: str) -> bool:
    return "".join((a or "").split()) == "".join(b.split())


def wait_ready(cid: str, token: str) -> None:
    for _ in range(45):
        st = call("GET", f"/{cid}", token, {"fields": "status_code,status"})
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise GraphError(f"画像の処理に失敗しました: {st.get('status')}")
        time.sleep(4)
    raise GraphError("画像の処理が終わりませんでした")


def post_instagram(page: dict, ig: dict, urls: list[str], caption: str) -> str:
    token, media = page["access_token"], f"/{ig['id']}/media"
    recent = call("GET", media, token, {"fields": "caption,permalink", "limit": 25})
    for m in recent.get("data", []):
        if same_text(m.get("caption"), caption):
            return f"同じ投稿がすでにあるため、投稿しませんでした {m.get('permalink')}"
    if len(urls) == 1:
        cid = call("POST", media, token, {"image_url": urls[0], "caption": caption})["id"]
    else:
        children = [call("POST", media, token, {"image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
        for c in children:
            wait_ready(c, token)
        cid = call(
            "POST", media, token, {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption}
        )["id"]
    wait_ready(cid, token)
    mid = call("POST", f"/{ig['id']}/media_publish", token, {"creation_id": cid})["id"]
    try:
        link = call("GET", f"/{mid}", token, {"fields": "permalink"}).get("permalink")
    except GraphError:
        link = "（URLは取得できませんでした）"
    return f"投稿しました {link}"


def post_facebook(page: dict, images: list[Path], caption: str) -> str:
    token, pid = page["access_token"], page["id"]
    recent = call("GET", f"/{pid}/published_posts", token, {"fields": "message,permalink_url", "limit": 25})
    for m in recent.get("data", []):
        if same_text(m.get("message"), caption):
            return f"同じ投稿がすでにあるため、投稿しませんでした {m.get('permalink_url')}"
    photos = [call("POST", f"/{pid}/photos", token, {"published": "false"}, p)["id"] for p in images]
    params = {"message": caption}
    for i, fid in enumerate(photos):
        params[f"attached_media[{i}]"] = json.dumps({"media_fbid": fid})
    post_id = call("POST", f"/{pid}/feed", token, params)["id"]
    return f"投稿しました https://www.facebook.com/{post_id}"


def main() -> None:
    token = os.environ.get("META_TOKEN", "").strip()
    if not token:
        sys.exit("Secrets に RYOKAN_META_TOKEN が登録されていません。")
    try:
        missing = check_token(token)
        page, ig = find_accounts(token)
    except GraphError as e:
        sys.exit(f"接続の確認に失敗しました。{e}")
    if missing:
        sys.exit("権限が足りないため、ここで止めました。")

    post = load_post()
    if not post:
        if os.environ.get("PUBLISH") == "true":
            sys.exit("次に投稿するフォルダの名前が next.txt にありません。")
        print("接続できました。次の投稿が next.txt にないため、投稿はしていません。")
        return
    name, images, caption = post
    print(f"投稿: {name}（画像{len(images)}枚、投稿文{len(caption)}文字）\n{'-' * 30}\n{caption}\n{'-' * 30}")
    if os.environ.get("PUBLISH") != "true":
        print("確認だけのモードです。投稿はしていません。")
        return

    base = os.environ["IMAGE_BASE"].rstrip("/")
    urls = [f"{base}/posts/{name}/{urllib.parse.quote(p.name)}" for p in images]
    failed = False
    for place, job in (
        ("Instagram", lambda: post_instagram(page, ig, urls, caption)),
        ("Facebook", lambda: post_facebook(page, images, caption)),
    ):
        try:
            print(f"{place}: {job()}")
        except GraphError as e:
            failed = True
            print(f"::error::{place} に投稿できませんでした。{e}")
    if failed:
        sys.exit("もう一度実行すると、まだ出ていない場所にだけ投稿します。")


if __name__ == "__main__":
    main()
