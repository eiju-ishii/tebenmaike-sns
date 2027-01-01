"""Instagram のトークンの有効期限を調べ、残り10日以内になったら GitHub の Issue でお知らせします。

トークンの更新や投稿はしません。表示するのは期限の日付だけで、トークンの中身は表示しません。

環境変数
  TABENMAIKE_TOKEN / TOMIYA_TOKEN : GitHub の Secrets から渡されます
  NOTIFY                          : "true" のときだけ Issue を作ります
  GH_TOKEN / GITHUB_REPOSITORY / GITHUB_REPOSITORY_OWNER : Issue を作るときに使います
"""
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

VERSION = os.environ.get("GRAPH_VERSION", "v27.0")
JST = ZoneInfo("Asia/Tokyo")
NOTICE_DAYS = 10
ACCOUNTS = [
    ("食べんまいけ", "TABENMAIKE_TOKEN", "IG_ACCESS_TOKEN"),
    ("富屋旅館", "TOMIYA_TOKEN", "TOMIYA_IG_ACCESS_TOKEN"),
]


class TokenInvalid(Exception):
    """期限切れや取り消しで、トークンがもう使えない"""


def fetch(token: str) -> dict:
    url = f"https://graph.facebook.com/{VERSION}/debug_token?" + urllib.parse.urlencode({"input_token": token})
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.load(res).get("data", {})
    except urllib.error.HTTPError as e:
        try:
            code = json.load(e).get("error", {}).get("code")
        except Exception:
            code = None
        if code == 190:
            raise TokenInvalid from None
        raise RuntimeError(f"期限を調べられませんでした（HTTP {e.code}, code={code}）") from None
    except OSError as e:
        raise RuntimeError(f"接続に失敗しました（{type(e).__name__}）") from None


def expiry(data: dict) -> dt.date | None:
    """使えなくなる日（日本時間）。期限なしなら None。"""
    if data.get("is_valid") is False:
        raise TokenInvalid
    if "expires_at" not in data:
        raise RuntimeError("Meta の返事に有効期限がありませんでした")
    # データへのアクセス期限が先に来ることもあるので、早いほうを使う
    times = [t for t in (data["expires_at"], data.get("data_access_expires_at")) if t]
    return dt.datetime.fromtimestamp(min(times), JST).date() if times else None


def notify(title: str, body: str, state: str) -> None:
    """同じ題名の Issue がなければ作ります（毎日同じお知らせが増えないように）。"""
    if os.environ.get("NOTIFY") != "true":
        print("  （確認だけのため、お知らせは作りません）")
        return
    repo = os.environ["GITHUB_REPOSITORY"]
    found = subprocess.run(
        ["gh", "issue", "list", "-R", repo, "--state", state, "--limit", "200", "--json", "title"],
        check=True, capture_output=True, text=True,
    ).stdout
    if any(i["title"] == title for i in json.loads(found)):
        print("  お知らせは作成済みです。")
        return
    subprocess.run(
        ["gh", "issue", "create", "-R", repo, "--title", title, "--body", body,
         "--assignee", os.environ["GITHUB_REPOSITORY_OWNER"]],
        check=True,
    )


def main() -> None:
    today = dt.datetime.now(JST).date()
    failed = False
    for name, env, secret in ACCOUNTS:
        how = (
            f"Claude の「SNS投稿」プロジェクトで「{name}のトークンを更新したい」と伝えてください。1手順ずつご案内します。\n\n"
            f"新しいトークンは、GitHub の Secrets の `{secret}` に登録します。"
            "**この画面やチャットには、トークンを貼らないでください。**"
        )
        try:
            token = os.environ.get(env, "").strip()
            if not token:
                raise RuntimeError(f"Secrets に {secret} が登録されていません")
            day = expiry(fetch(token))
        except TokenInvalid:
            print(f"{name}: トークンが使えなくなっています。")
            notify(f"【至急】{name}のトークンが使えなくなっています", "自動投稿が止まります。\n\n" + how, "open")
            failed = True
            continue
        except RuntimeError as e:
            print(f"{name}: {e}")
            failed = True
            continue
        if day is None:
            print(f"{name}: 期限なし")
            continue
        left = (day - today).days
        print(f"{name}: 期限 {day}（残り{left}日）/ お知らせ開始日 {day - dt.timedelta(days=NOTICE_DAYS)}")
        if left <= NOTICE_DAYS:
            notify(f"{name}のトークンを更新してください（期限 {day}）",
                   f"{name}の自動投稿に使うトークンの期限は {day} です。\n\n" + how, "all")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
