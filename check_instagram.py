"""Instagram との接続確認（投稿はしません）。

GitHub の Secrets に入れた IG_ACCESS_TOKEN と IG_USER_ID が正しいかを調べ、
アカウント名だけを表示します。トークンの中身は表示しません。
"""
import json
import os
import sys
import urllib.error
import urllib.request

VERSION = os.environ.get("GRAPH_VERSION", "v27.0")


def main() -> None:
    token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    user_id = os.environ.get("IG_USER_ID", "").strip()
    if not token:
        sys.exit("IG_ACCESS_TOKEN が登録されていません（Settings → Secrets and variables → Actions）")
    if not user_id:
        sys.exit("IG_USER_ID が登録されていません（Settings → Secrets and variables → Actions）")

    url = f"https://graph.facebook.com/{VERSION}/{user_id}?fields=username,name"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            data = json.load(res)
    except urllib.error.HTTPError as e:
        try:
            err = json.load(e).get("error", {})
        except Exception:
            err = {}
        sys.exit(
            f"接続に失敗しました（HTTP {e.code}）: "
            f"{err.get('message', '詳細不明')} (code={err.get('code')}, subcode={err.get('error_subcode')})"
        )
    except urllib.error.URLError as e:
        sys.exit(f"接続に失敗しました: {e.reason}")

    print("接続できました。")
    print(f"アカウント名: {data.get('username')}")


if __name__ == "__main__":
    main()
