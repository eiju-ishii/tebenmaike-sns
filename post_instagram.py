"""作ったメニュー画像を Instagram に投稿します。

環境変数
  IG_ACCESS_TOKEN / IG_USER_ID : GitHub の Secrets から渡されます
  PAGE_URL / FILE_NAME         : 公開した画像の場所
  DRY_RUN                      : "true" なら投稿せずに内容の確認だけ行います
  REQUIRE_FRESH_MENU           : "true" なら menu.csv が今週分でないとき、投稿せずにエラーにします
トークンの中身は表示しません。
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

VERSION = os.environ.get("GRAPH_VERSION", "v27.0")
BASE = f"https://graph.facebook.com/{VERSION}"
TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()
USER_ID = os.environ.get("IG_USER_ID", "").strip()


def call(method: str, path: str, params: dict | None = None) -> dict:
    url = BASE + path
    data = None
    if method == "POST":
        data = urllib.parse.urlencode(params or {}).encode()
    elif params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url, data=data, method=method, headers={"Authorization": f"Bearer {TOKEN}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        try:
            err = json.load(e).get("error", {})
        except Exception:
            err = {}
        sys.exit(
            f"Instagram からエラーが返りました（HTTP {e.code}）: {err.get('message', '詳細不明')} "
            f"(code={err.get('code')}, subcode={err.get('error_subcode')})"
        )
    except urllib.error.URLError as e:
        sys.exit(f"接続に失敗しました: {e.reason}")


def check_fresh_menu() -> None:
    """menu.csv の最初の日付が「今日から3日以内」でなければ、投稿せずに止めます。

    先週のメニューを、間違えてもう一度投稿しないための安全策です。
    """
    today = dt.date.fromisoformat(os.environ["TODAY"]) if os.environ.get("TODAY") else dt.datetime.now(ZoneInfo("Asia/Tokyo")).date()
    with open("menu.csv", encoding="utf-8-sig", newline="") as fh:
        dates = [dt.date.fromisoformat(r["date"].strip()) for r in csv.DictReader(fh) if r.get("date", "").strip()]
    if not dates:
        sys.exit("menu.csv に日付がありません。")
    first = min(dates)
    diff = (first - today).days
    if not 0 <= diff <= 3:
        sys.exit(
            f"今週分のメニューが登録されていないため、投稿しませんでした。"
            f"（今日: {today} / menu.csv の最初の日付: {first}）"
            f" menu.csv を今週分に書き換えてから、手動で実行してください。"
        )
    print(f"menu.csv は今週分です（最初の日付: {first}）。")


def wait_for_image(url: str) -> None:
    """公開した画像が見えるようになるまで待ちます（最大約2分）。"""
    for _ in range(30):
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=20) as res:
                if res.status == 200:
                    print("画像が公開されていることを確認しました。")
                    return
        except Exception:
            pass
        time.sleep(4)
    sys.exit(f"画像が公開されませんでした: {url}")


def main() -> None:
    if not TOKEN or not USER_ID:
        sys.exit("IG_ACCESS_TOKEN と IG_USER_ID を Secrets に登録してください")
    if os.environ.get("REQUIRE_FRESH_MENU", "false").lower() == "true":
        check_fresh_menu()
    dry_run = os.environ.get("DRY_RUN", "true").lower() != "false"
    page_url = os.environ.get("PAGE_URL", "").rstrip("/")
    file_name = os.environ.get("FILE_NAME", "menu.jpg")
    image_url = f"{page_url}/{file_name}"
    caption = Path("output/caption.txt").read_text(encoding="utf-8").strip()

    print(f"画像のURL: {image_url}")
    print(f"キャプション（{len(caption)}文字）:")
    print("-" * 30)
    print(caption)
    print("-" * 30)

    wait_for_image(image_url)

    if dry_run:
        print("確認だけのモードです。Instagram には投稿していません。")
        return

    container = call("POST", f"/{USER_ID}/media", {"image_url": image_url, "caption": caption})
    cid = container["id"]
    print("投稿の下書きを作りました。処理を待っています…")

    for _ in range(30):
        st = call("GET", f"/{cid}", {"fields": "status_code,status"})
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            sys.exit(f"画像の処理に失敗しました: {st}")
        time.sleep(4)
    else:
        sys.exit("画像の処理が終わりませんでした")

    published = call("POST", f"/{USER_ID}/media_publish", {"creation_id": cid})
    media_id = published["id"]
    info = call("GET", f"/{media_id}", {"fields": "permalink"})
    print("投稿しました。")
    print(f"投稿のURL: {info.get('permalink')}")


if __name__ == "__main__":
    main()
