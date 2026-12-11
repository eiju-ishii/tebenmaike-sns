#!/usr/bin/env python3
"""週間日替わり弁当メニューの画像(JPEG)と投稿用キャプションを menu.csv から作る。

使い方:
    python generate_menu.py            # menu.csv -> output/menu.jpg, output/caption.txt
    python generate_menu.py my.csv     # 別のCSVを使う

menu.csv の形式（1行目は見出し、日付は YYYY-MM-DD）:
    date,main1,main2
    2026-12-14,鶏肉のピザ風グリル,赤魚の照り焼き
曜日は日付から自動で決まるので、手で書く必要はありません。

menu.csv には、2週間分以上をまとめて書いても構いません。
画像にするのは「今日以降で、いちばん近い週（月〜日）」の分だけです。
過ぎた週は、消さなくても無視されます。
"""
import csv
import datetime as dt
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
OUT_DIR = BASE / "output"

W, H = 1080, 1440
GREEN = (20, 64, 30)          # #14401E 見出し・メニュー文字
GOLD = (201, 168, 100)        # 飾り線
SAND = (233, 216, 170)        # #E9D8AA フッター
CREAM = (251, 245, 230)       # 背景
CORAL = (209, 105, 82)        # #D16952 曜日の四角・注意書き
WHITE = (255, 255, 255)

WEEKDAYS = "月火水木金土日"
NOTE = "※平日のみ　※仕入れ状況等により内容が変わる場合があります"
STORES = "グリーンモール店・マルート店"
TITLE = "今週の日替わり弁当"
SUBTITLE = "お肉とお魚のメイン2品"

FONT_CANDIDATES = [
    os.environ.get("FONT_PATH", ""),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
]


def find_font() -> str:
    for p in FONT_CANDIDATES:
        if p and Path(p).exists():
            return p
    sys.exit("日本語フォントが見つかりません。fonts-noto-cjk を入れるか、環境変数 FONT_PATH で指定してください。")


FONT_PATH = find_font()


def font(size: int) -> ImageFont.FreeTypeFont:
    # .ttc の中から日本語(JP)の字形を選ぶ
    for index in range(8):
        try:
            f = ImageFont.truetype(FONT_PATH, size, index=index)
        except OSError:
            break
        if "JP" in " ".join(f.getname()):
            return f
    return ImageFont.truetype(FONT_PATH, size)


def text_w(draw: ImageDraw.ImageDraw, s: str, f: ImageFont.FreeTypeFont) -> int:
    return int(draw.textlength(s, font=f))


def fit_font(draw, s, max_w, start, minimum=24):
    """文字が max_w に収まる最大サイズのフォントを返す。"""
    size = start
    while size > minimum:
        f = font(size)
        if text_w(draw, s, f) <= max_w:
            return f
        size -= 2
    return font(minimum)


def ink_bbox(s: str, f: ImageFont.FreeTypeFont):
    """実際にインクが乗る範囲（全角カッコなどの余白を含めない）を返す。"""
    pad = 20
    w = int(f.getlength(s)) + pad * 2 + f.size
    h = f.size * 2 + pad * 2
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text((pad, pad), s, font=f, fill=255)
    l, t, r, b = m.getbbox()
    return l - pad, t - pad, r - pad, b - pad


def centered(draw, y, s, f, fill, cx=W // 2):
    """文字の見た目(インク)の中心を (cx, y) に合わせて描く。"""
    l, t, r, b = ink_bbox(s, f)
    draw.text((cx - (l + r) / 2, y - (t + b) / 2), s, font=f, fill=fill)


def diamond(draw, cx, cy, r, fill):
    draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)


def rule_with_diamond(draw, y, x0, x1, gap=22):
    """左右の細い線の真ん中にひし形を置いた区切り線。"""
    cx = (x0 + x1) // 2
    draw.line([(x0, y), (cx - gap, y)], fill=GOLD, width=3)
    draw.line([(cx + gap, y), (x1, y)], fill=GOLD, width=3)
    diamond(draw, cx, y, 9, GOLD)


def load_rows(csv_path: Path):
    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as fh:
        for i, r in enumerate(csv.DictReader(fh), start=2):
            try:
                d = dt.date.fromisoformat(r["date"].strip())
            except (KeyError, ValueError):
                sys.exit(f"{csv_path.name} の{i}行目：日付は 2026-12-14 の形で書いてください（{r.get('date')!r}）")
            m1, m2 = (r.get("main1") or "").strip(), (r.get("main2") or "").strip()
            if not m1:
                sys.exit(f"{csv_path.name} の{i}行目：main1 が空です")
            rows.append((d, m1, m2))
    if not rows:
        sys.exit("メニューが1行もありません")
    rows.sort(key=lambda r: r[0])
    return rows


def fmt_date(d: dt.date) -> str:
    return f"{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）"


def render(rows, out_path: Path):
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)

    # 上の飾り線（1本線＋中央に大小3つのひし形）
    d.line([(40, 60), (470, 60)], fill=GOLD, width=3)
    d.line([(610, 60), (1040, 60)], fill=GOLD, width=3)
    diamond(d, 540, 60, 13, GOLD)
    diamond(d, 500, 60, 7, GOLD)
    diamond(d, 580, 60, 7, GOLD)

    # タイトル
    centered(d, 170, TITLE, fit_font(d, TITLE, 1000, 104), GREEN)

    # 日付の帯
    d.rounded_rectangle([62, 252, 1018, 378], radius=22, fill=GREEN)
    first, last = rows[0][0], rows[-1][0]
    date_s = f"{first.month}/{first.day}（{WEEKDAYS[first.weekday()]}）〜{last.month}/{last.day}（{WEEKDAYS[last.weekday()]}）"
    centered(d, 315, date_s, fit_font(d, date_s, 900, 72), WHITE)

    # サブタイトル（両脇に細い線）
    centered(d, 423, SUBTITLE, font(59), GREEN)
    d.line([(40, 423), (190, 423)], fill=GOLD, width=3)
    d.line([(890, 423), (1040, 423)], fill=GOLD, width=3)

    # 曜日ごとの行（行数が変わっても全体の高さ 485〜1230 に収める）
    top, bottom = 485, 1232
    n = len(rows)
    row_h = (bottom - top) / n
    f_dow = font(66)
    # メニュー文字の大きさは全行で同じにする（いちばん長い行が収まる大きさに合わせる）
    size = 46
    all_lines = [s for _, m1, m2 in rows for s in (m1, m2) if s]
    while size > 28 and any(text_w(d, s, font(size)) > 840 for s in all_lines):
        size -= 2
    f_menu = font(size)
    gap = int(size * 1.25)
    for i, (day, m1, m2) in enumerate(rows):
        y0 = top + i * row_h
        cy = y0 + row_h / 2 - 12
        # 曜日の四角
        d.rounded_rectangle([41, cy - 55, 167, cy + 55], radius=10, fill=CORAL)
        centered(d, cy, WEEKDAYS[day.weekday()], f_dow, WHITE, cx=104)
        # メニュー
        lines = [s for s in (m1, m2) if s]
        start = cy - gap * (len(lines) - 1) / 2
        for j, s in enumerate(lines):
            left, t, r_, b = d.textbbox((0, 0), s, font=f_menu)
            d.text((190, start + j * gap - (t + b) / 2), s, font=f_menu, fill=GREEN)
        if i < n - 1:
            rule_with_diamond(d, int(y0 + row_h - 1), 41, 1039)

    # 注意書き
    d.line([(40, 1245), (1040, 1245)], fill=GOLD, width=3)
    centered(d, 1287, NOTE, fit_font(d, NOTE, 1000, 32), CORAL)
    d.line([(40, 1318), (1040, 1318)], fill=GOLD, width=3)

    # フッター
    d.rectangle([0, 1332, W, H], fill=SAND)
    logo_path = BASE / "logo.png"
    if logo_path.exists():
        logo = Image.open(logo_path).convert("RGBA")
        lh = 92
        logo = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
        img.paste(logo, (48, 1332 + (H - 1332 - lh) // 2), logo)
    centered(d, 1386, STORES, fit_font(d, STORES, 660, 48), GREEN, cx=710)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=95)


def caption(rows) -> str:
    first, last = rows[0][0], rows[-1][0]
    head = f"【今週の日替わり弁当】{first.month}/{first.day}({WEEKDAYS[first.weekday()]})〜{last.month}/{last.day}({WEEKDAYS[last.weekday()]})"
    body = []
    for day, m1, m2 in rows:
        body.append(f"{day.month}/{day.day}({WEEKDAYS[day.weekday()]})")
        body.append(f"・{m1}")
        if m2:
            body.append(f"・{m2}")
        body.append("")
    return "\n".join(
        [
            head,
            "お肉とお魚、2品のメインが入った日替わり弁当です🍱",
            "",
            *body,
            "※日替わり弁当は平日のみの販売です。",
            "※仕入れ状況等により、内容が変更になる場合があります。",
            "",
            "📍グリーンモール店／マルート店",
            "ご予約・ご注文はお電話でも承ります。",
            "",
            "#お弁当 #日替わり弁当 #日替わりメニュー #テイクアウト #ランチ #手作り弁当",
            "",
        ]
    )


def today_jst() -> dt.date:
    """今日の日付（日本時間）。試験用に環境変数 TODAY で上書きできます。"""
    if os.environ.get("TODAY"):
        return dt.date.fromisoformat(os.environ["TODAY"])
    return dt.datetime.now(ZoneInfo("Asia/Tokyo")).date()


def select_week(rows, today: dt.date):
    """今日以降でいちばん近い日が属する週（月〜日）の行だけを返す。"""
    upcoming = [r for r in rows if r[0] >= today]
    if not upcoming:
        sys.exit(
            f"今日（{today}）以降のメニューが menu.csv にありません。"
            "次の週のメニューを追加してください。"
        )
    monday = upcoming[0][0] - dt.timedelta(days=upcoming[0][0].weekday())
    sunday = monday + dt.timedelta(days=6)
    return [r for r in rows if monday <= r[0] <= sunday]


def main():
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "menu.csv"
    all_rows = load_rows(csv_path)
    rows = select_week(all_rows, today_jst())
    render(rows, OUT_DIR / "menu.jpg")
    (OUT_DIR / "caption.txt").write_text(caption(rows), encoding="utf-8")
    # 投稿前の「今週分かどうか」の確認に使います
    (OUT_DIR / "week_start.txt").write_text(rows[0][0].isoformat(), encoding="utf-8")
    print(
        f"作成しました: {OUT_DIR / 'menu.jpg'} / {OUT_DIR / 'caption.txt'}"
        f"（{rows[0][0]}〜{rows[-1][0]}、{len(rows)}日分。menu.csv 全体は{len(all_rows)}日分）"
    )


if __name__ == "__main__":
    main()
