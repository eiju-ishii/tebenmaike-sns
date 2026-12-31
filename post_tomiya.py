"""ビジネス富屋旅館の Instagram に、予定表（tomiya/schedule.csv）の動画をリールとして投稿します。

使い方
  python post_tomiya.py plan     : 今日投稿する動画があるか調べる（ネット接続なし）
  python post_tomiya.py check    : 旅館アカウントにつながるか確認する（投稿しません）
  python post_tomiya.py publish  : 夜7時まで待って投稿する

環境変数
  IG_ACCESS_TOKEN / IG_USER_ID : 旅館用の Secrets（TOMIYA_…）から渡されます
  BENTO_IG_USER_ID             : 食べんまいけのアカウント番号（取り違え防止の照合用）
  PAGE_URL                     : 動画を公開した場所
トークンの中身は表示しません。
"""
import csv
import datetime as dt
import os
import re
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import post_instagram as ig

JST = ZoneInfo("Asia/Tokyo")
POST_TIME = dt.time(19, 0)
DIR = Path(__file__).resolve().parent / "tomiya"


def now() -> dt.datetime:
    return dt.datetime.now(JST)


def load() -> list[dict]:
    """予定表を読み、書きまちがいがあれば止めます。"""
    with open(DIR / "schedule.csv", encoding="utf-8-sig", newline="") as f:
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]
    seen = set()
    for r in rows:
        try:
            dt.date.fromisoformat(r["date"])
        except (KeyError, ValueError):
            sys.exit(f"日付は 2027-01-04 の形で書いてください: {r}")
        if r["date"] in seen:
            sys.exit(f"同じ日の予定が2つあります: {r['date']}")
        seen.add(r["date"])
        if r.get("status") not in ("準備中", "投稿する"):
            sys.exit(f"status は「準備中」か「投稿する」にしてください: {r}")
        for key in ("video", "caption"):
            name = r.get(key, "")
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.(mp4|txt)", name) or not (DIR / name).is_file():
                sys.exit(f"ファイルが見つからないか、名前に使えない文字があります: {name}")
        text = caption_of(r)
        if not text or len(text) > 2200 or text.count("#") > 30:
            sys.exit(f"投稿文は1〜2200文字、ハッシュタグは30個までです: {r['caption']}")
    return rows


def caption_of(row: dict) -> str:
    return (DIR / row["caption"]).read_text(encoding="utf-8").strip()


def due() -> dict | None:
    today = now().date().isoformat()
    return next((r for r in load() if r["date"] == today and r["status"] == "投稿する"), None)


def check_account() -> None:
    if not ig.TOKEN or not ig.USER_ID:
        sys.exit("TOMIYA_IG_ACCESS_TOKEN と TOMIYA_IG_USER_ID を Secrets に登録してください")
    if ig.USER_ID == os.environ.get("BENTO_IG_USER_ID", "").strip():
        sys.exit("食べんまいけのアカウント番号が入っています。旅館の番号に直してください。")
    info = ig.call("GET", f"/{ig.USER_ID}", {"fields": "username,name"})
    print(f"接続できました。アカウント名: {info.get('username')}（{info.get('name')}）")


def key(text: str) -> str:
    return re.sub(r"\s+", "", text or "")[:80]


def already_posted(caption: str) -> bool:
    """予備の実行で二重に投稿しないよう、最近の投稿に同じ文章がないか調べます。"""
    media = ig.call("GET", f"/{ig.USER_ID}/media", {"fields": "caption,permalink", "limit": "25"})
    for m in media.get("data", []):
        if key(m.get("caption", "")) == key(caption):
            print(f"この動画は投稿済みです: {m.get('permalink')}")
            return True
    return False


def publish() -> None:
    row = due()
    if not row:
        print("今日投稿する動画はありません。")
        return
    check_account()
    caption = caption_of(row)
    if already_posted(caption):
        return
    url = f"{os.environ['PAGE_URL'].rstrip('/')}/{row['video']}"
    ig.wait_for_image(url)
    cid = ig.call("POST", f"/{ig.USER_ID}/media", {
        "media_type": "REELS", "video_url": url, "caption": caption, "share_to_feed": "true",
    })["id"]
    print("投稿の下書きを作りました。動画の処理を待っています…")
    for _ in range(60):
        st = ig.call("GET", f"/{cid}", {"fields": "status_code,status"})
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"動画の処理に失敗しました: {st}")
        time.sleep(10)
    else:
        sys.exit("動画の処理が終わりませんでした")

    target = dt.datetime.combine(dt.date.fromisoformat(row["date"]), POST_TIME, JST)
    wait = (target - now()).total_seconds()
    if wait > 0:
        print(f"夜7時まで待ちます（あと{int(wait)}秒）")
        time.sleep(wait)
    media_id = ig.call("POST", f"/{ig.USER_ID}/media_publish", {"creation_id": cid})["id"]
    print("投稿しました。")
    info = ig.call("GET", f"/{media_id}", {"fields": "permalink"})
    print(f"投稿のURL: {info.get('permalink')}")


def plan() -> None:
    rows = load()
    for r in rows:
        print(f"{r['date']} 19:00  {r['video']}  [{r['status']}]")
    row = due()
    print(f"今日投稿する動画: {row['video'] if row else 'なし'}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"video={row['video'] if row else ''}\n")


if __name__ == "__main__":
    {"plan": plan, "check": check_account, "publish": publish}[sys.argv[1]]()
