#!/usr/bin/env python3
"""週間日替わり弁当メニューの画像(JPEG)と投稿用キャプションを menu.csv から作る。

使い方:
    python generate_menu.py            # menu.csv -> output/menu.jpg, output/caption.txt
    python generate_menu.py my.csv     # 別のCSVを使う

menu.csv の形式（1行目は見出し、日付は YYYY-MM-DD）:
    date,main1,main2
    2026-12-14,鶏肉のピザ風グリル,赤魚の照り焼き
曜日は日付から自動で決まるので、手で書く必要はありません。
お休みの日は main1 に「日替わり休み」と書きます（main2 に理由を書くと「日替わり休み（成人の日）」と表示）。

menu.csv には、2週間分以上をまとめて書いても構いません。
画像にするのは「今日以降で、いちばん近い週（月〜日）」の分だけです。
過ぎた週は、消さなくても無視されます。

画像の色とイラストは、その週の月曜日の月から季節を選んで自動で変わります。
    3〜4月=春（桜） 5〜6月=梅雨（紫陽花・雨粒） 7〜8月=夏（ひまわり・太陽） 9〜11月=秋（紅葉・いちょう） 12〜2月=冬（椿・雪）
試しに別の季節で作りたいときは、環境変数 SEASON に spring / rainy / summer / autumn / winter / standard を指定します。
"""
import csv
import math
import datetime as dt
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
OUT_DIR = BASE / "output"

W, H = 1080, 1440
WHITE = (255, 255, 255)

# 季節ごとの色。形は同じで、色とイラストだけを差し替えます。
#   main   … 見出し・メニュー文字・日付の帯
#   line   … 飾り線
#   footer … いちばん下の帯
#   bg     … 背景
#   accent … 曜日の四角・注意書き
THEMES = {
    "standard": dict(main=(20, 64, 30), line=(201, 168, 100), footer=(233, 216, 170),
                     bg=(251, 245, 230), accent=(209, 105, 82)),
    "spring": dict(main=(52, 92, 48), line=(226, 170, 186), footer=(248, 222, 230),
                   bg=(254, 246, 247), accent=(214, 108, 140)),
    "rainy": dict(main=(52, 62, 118), line=(158, 166, 214), footer=(222, 226, 244),
                  bg=(247, 248, 253), accent=(112, 96, 176)),
    "summer": dict(main=(176, 66, 10), line=(246, 182, 40), footer=(255, 222, 110),
                   bg=(255, 251, 230), accent=(238, 110, 16)),
    "autumn": dict(main=(96, 52, 24), line=(206, 150, 82), footer=(240, 216, 182),
                   bg=(252, 244, 232), accent=(194, 78, 40)),
    "winter": dict(main=(26, 54, 96), line=(150, 176, 206), footer=(216, 228, 242),
                   bg=(247, 250, 253), accent=(184, 50, 62)),
}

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


def rule_with_diamond(draw, y, x0, x1, color, gap=22):
    """左右の細い線の真ん中にひし形を置いた区切り線。"""
    cx = (x0 + x1) // 2
    draw.line([(x0, y), (cx - gap, y)], fill=color, width=3)
    draw.line([(cx + gap, y), (x1, y)], fill=color, width=3)
    diamond(draw, cx, y, 9, color)


# ---------------------------------------------------------------- 季節のイラスト
# 4倍の大きさで描いてから縮めて、線のギザギザをなくします。
SS = 4


def oval(cx, cy, rx, ry, angle, n=40):
    """傾けただ円の頂点（angle は度。0 で横長）。"""
    a = math.radians(angle)
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return pts


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def draw_sakura(d, cx, cy, r, rot=0, color=(244, 170, 192), center=(214, 96, 128)):
    for k in range(5):
        ang = rot - 90 + 72 * k
        px, py = polar(cx, cy, r * 0.52, ang)
        d.polygon(oval(px, py, r * 0.5, r * 0.36, ang), fill=color)
        # 花びらの先の切れ込み
        tx, ty = polar(cx, cy, r * 1.04, ang)
        lx, ly = polar(tx, ty, r * 0.2, ang + 150)
        rx_, ry_ = polar(tx, ty, r * 0.2, ang - 150)
        d.polygon([(tx, ty), (lx, ly), polar(cx, cy, r * 0.84, ang), (rx_, ry_)], fill=(0, 0, 0, 0))
    d.ellipse([cx - r * 0.17, cy - r * 0.17, cx + r * 0.17, cy + r * 0.17], fill=center)
    for k in range(5):
        ang = rot - 54 + 72 * k
        x, y = polar(cx, cy, r * 0.3, ang)
        d.line([(cx, cy), (x, y)], fill=center, width=max(2, int(r * 0.04)))
        d.ellipse([x - r * 0.05, y - r * 0.05, x + r * 0.05, y + r * 0.05], fill=center)


def draw_petal(d, cx, cy, r, ang, color=(244, 170, 192)):
    d.polygon(oval(cx, cy, r, r * 0.6, ang), fill=color)


def draw_sunflower(d, cx, cy, r):
    for k in range(18):
        ang = 20 * k
        px, py = polar(cx, cy, r * 0.68, ang)
        d.polygon(oval(px, py, r * 0.36, r * 0.13, ang), fill=(246, 192, 38))
    for k in range(18):
        ang = 20 * k + 10
        px, py = polar(cx, cy, r * 0.62, ang)
        d.polygon(oval(px, py, r * 0.32, r * 0.12, ang), fill=(236, 164, 24))
    d.ellipse([cx - r * 0.38, cy - r * 0.38, cx + r * 0.38, cy + r * 0.38], fill=(118, 72, 30))
    for k in range(14):
        x, y = polar(cx, cy, r * 0.2 + (k % 3) * r * 0.05, k * 51)
        d.ellipse([x - r * 0.035, y - r * 0.035, x + r * 0.035, y + r * 0.035], fill=(84, 48, 18))


def draw_asagao(d, cx, cy, r, color=(98, 112, 214)):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    star = []
    for k in range(10):
        rr = r * (0.62 if k % 2 == 0 else 0.22)
        star.append(polar(cx, cy, rr, -90 + 36 * k))
    d.polygon(star, fill=(236, 240, 255))
    d.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16], fill=(255, 255, 255))


def draw_sun(d, cx, cy, r):
    """太陽：丸と三角の光。"""
    for k in range(12):
        ang = 30 * k
        tip = polar(cx, cy, r * 1.0, ang)
        l = polar(cx, cy, r * 0.66, ang - 11)
        rr = polar(cx, cy, r * 0.66, ang + 11)
        d.polygon([l, tip, rr], fill=(250, 170, 20))
    d.ellipse([cx - r * 0.6, cy - r * 0.6, cx + r * 0.6, cy + r * 0.6], fill=(255, 128, 24))
    d.ellipse([cx - r * 0.48, cy - r * 0.48, cx + r * 0.48, cy + r * 0.48], fill=(255, 158, 32))


def draw_leaf(d, cx, cy, r, ang, color):
    """細長い葉（ang の向きに伸びる）。"""
    px, py = polar(cx, cy, r * 0.5, ang)
    d.polygon(oval(px, py, r * 0.55, r * 0.22, ang), fill=color)


def draw_ajisai(d, cx, cy, r, colors=((126, 146, 222), (156, 128, 210), (104, 160, 214))):
    """紫陽花：小さな4枚花びらの花を丸く集める。"""
    import random
    rnd = random.Random(int(cx + cy))
    for ang in (150, 30):
        draw_leaf(d, cx, cy + r * 0.35, r * 1.25, ang, (76, 140, 92))
    pts = [(0, 0)]
    for ring, n in ((0.45, 6), (0.82, 11)):
        pts += [(ring * math.cos(2 * math.pi * k / n + ring), ring * math.sin(2 * math.pi * k / n + ring)) for k in range(n)]
    fr = r * 0.27
    for x, y in sorted(pts, key=lambda q: q[1]):
        fx, fy = cx + x * r * 0.85, cy + y * r * 0.85
        col = colors[rnd.randrange(len(colors))]
        rot = rnd.uniform(0, 90)
        for k in range(4):
            px, py = polar(fx, fy, fr * 0.5, rot + 90 * k)
            d.polygon(oval(px, py, fr * 0.52, fr * 0.42, rot + 90 * k), fill=col)
        d.ellipse([fx - fr * 0.12, fy - fr * 0.12, fx + fr * 0.12, fy + fr * 0.12], fill=(246, 246, 255))


def draw_drop(d, cx, cy, r, color=(132, 178, 226)):
    """しずく（上がとがった形）。"""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    d.polygon([(cx - r * 0.92, cy - r * 0.38), (cx, cy - r * 2.3), (cx + r * 0.92, cy - r * 0.38)], fill=color)
    d.ellipse([cx - r * 0.5, cy - r * 0.35, cx - r * 0.15, cy], fill=(236, 244, 252))


def draw_momiji(d, cx, cy, r, rot=0, color=(214, 70, 44)):
    lobes = [(0, 1.0), (-42, 0.92), (42, 0.92), (-86, 0.7), (86, 0.7), (-128, 0.38), (128, 0.38)]
    for off, L in lobes:
        ang = rot - 90 + off
        tip = polar(cx, cy, r * L, ang)
        l = polar(cx, cy, r * L * 0.45, ang - 17)
        rr = polar(cx, cy, r * L * 0.45, ang + 17)
        d.polygon([(cx, cy), l, tip, rr], fill=color)
    d.ellipse([cx - r * 0.2, cy - r * 0.2, cx + r * 0.2, cy + r * 0.2], fill=color)
    end = polar(cx, cy, r * 0.55, rot + 90)
    d.line([(cx, cy), end], fill=color, width=max(2, int(r * 0.07)))


def draw_ginkgo(d, cx, cy, r, rot=0, color=(236, 186, 40)):
    # 扇形（上の真ん中に小さな切れ込み）
    box = [cx - r, cy - r, cx + r, cy + r]
    d.pieslice(box, rot - 90 - 62, rot - 90 - 3, fill=color)
    d.pieslice(box, rot - 90 + 3, rot - 90 + 62, fill=color)
    d.ellipse([cx - r * 0.12, cy - r * 0.12, cx + r * 0.12, cy + r * 0.12], fill=color)
    end = polar(cx, cy, r * 0.5, rot + 90)
    d.line([(cx, cy), end], fill=color, width=max(2, int(r * 0.08)))


def draw_tsubaki(d, cx, cy, r, rot=0):
    for ang in (rot + 200, rot + 330):
        draw_leaf(d, cx, cy, r * 1.35, ang, (54, 104, 62))
    for k in range(5):
        px, py = polar(cx, cy, r * 0.45, rot - 90 + 72 * k)
        d.ellipse([px - r * 0.55, py - r * 0.55, px + r * 0.55, py + r * 0.55], fill=(196, 40, 58))
    for k in range(5):
        px, py = polar(cx, cy, r * 0.45, rot - 54 + 72 * k)
        d.line([(cx, cy), (px, py)], fill=(168, 28, 46), width=max(2, int(r * 0.04)))
    d.ellipse([cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3], fill=(250, 212, 70))
    d.ellipse([cx - r * 0.14, cy - r * 0.14, cx + r * 0.14, cy + r * 0.14], fill=(240, 236, 200))


def draw_snow(d, cx, cy, r, color=(150, 184, 222)):
    w = max(2, int(r * 0.12))
    for k in range(6):
        ang = -90 + 60 * k
        end = polar(cx, cy, r, ang)
        d.line([(cx, cy), end], fill=color, width=w)
        bx, by = polar(cx, cy, r * 0.58, ang)
        for side in (-45, 45):
            d.line([(bx, by), polar(bx, by, r * 0.32, ang + side)], fill=color, width=w)
    d.ellipse([cx - w, cy - w, cx + w, cy + w], fill=color)


def corner_motifs(season, mirror):
    """左上の飾り（mirror=True で右上用に左右反転）。座標は 1 倍のときの値。"""
    def X(x):
        return W - x if mirror else x
    flip = -1 if mirror else 1
    if season == "spring":
        return [
            lambda d: draw_sakura(d, X(86) * SS, 168 * SS, 58 * SS, rot=10 * flip),
            lambda d: draw_sakura(d, X(158) * SS, 96 * SS, 30 * SS, rot=-20 * flip, color=(248, 196, 210)),
            lambda d: draw_petal(d, X(32) * SS, 94 * SS, 12 * SS, 30 * flip),
            lambda d: draw_petal(d, X(176) * SS, 222 * SS, 10 * SS, -40 * flip, (248, 196, 210)),
        ]
    if season == "rainy":
        return [
            lambda d: draw_ajisai(d, X(86) * SS, 160 * SS, 58 * SS),
            lambda d: draw_drop(d, X(158) * SS, 104 * SS, 13 * SS),
            lambda d: draw_drop(d, X(34) * SS, 92 * SS, 9 * SS),
            lambda d: draw_drop(d, X(176) * SS, 214 * SS, 8 * SS),
        ]
    if season == "summer":
        return [
            lambda d: draw_leaf(d, X(86) * SS, 168 * SS, 70 * SS, 130 if mirror else 50, (78, 146, 64)),
            lambda d: draw_sunflower(d, X(86) * SS, 160 * SS, 60 * SS),
            lambda d: draw_sun(d, X(160) * SS, 94 * SS, 34 * SS),
            lambda d: draw_sunflower(d, X(30) * SS, 88 * SS, 17 * SS),
        ]
    if season == "autumn":
        return [
            lambda d: draw_momiji(d, X(86) * SS, 166 * SS, 62 * SS, rot=-14 * flip),
            lambda d: draw_ginkgo(d, X(160) * SS, 98 * SS, 30 * SS, rot=24 * flip),
            lambda d: draw_momiji(d, X(30) * SS, 90 * SS, 18 * SS, rot=30 * flip, color=(232, 132, 44)),
        ]
    if season == "winter":
        return [
            lambda d: draw_tsubaki(d, X(88) * SS, 168 * SS, 46 * SS, rot=8 * flip),
            lambda d: draw_snow(d, X(160) * SS, 94 * SS, 24 * SS),
            lambda d: draw_snow(d, X(30) * SS, 92 * SS, 13 * SS),
            lambda d: draw_snow(d, X(178) * SS, 214 * SS, 10 * SS),
        ]
    return []


def paste_illustrations(img, season):
    motifs = corner_motifs(season, False) + corner_motifs(season, True)
    if not motifs:
        return
    layer = Image.new("RGBA", (W * SS, 270 * SS), (0, 0, 0, 0))
    for m in motifs:
        sub = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        m(ImageDraw.Draw(sub))
        layer.alpha_composite(sub)
    layer = layer.resize((W, 270), Image.LANCZOS)
    img.paste(layer, (0, 0), layer)


def season_of(d: dt.date) -> str:
    if os.environ.get("SEASON"):
        s = os.environ["SEASON"].strip().lower()
        if s not in THEMES:
            sys.exit(f"SEASON は {' / '.join(THEMES)} のどれかにしてください（{s!r}）")
        return s
    return {3: "spring", 4: "spring", 5: "rainy", 6: "rainy", 7: "summer", 8: "summer",
            9: "autumn", 10: "autumn", 11: "autumn"}.get(d.month, "winter")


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


def is_closed(m1: str) -> bool:
    """main1 が「日替わり休み」などのお休みの日か。"""
    return m1.startswith("日替わり休み") or m1 in ("休み", "お休み", "定休日")


def closed_text(m1: str, m2: str) -> str:
    """お休みの日の表示（例: 日替わり休み（成人の日））。"""
    return f"{m1}（{m2}）" if m2 else m1


def fmt_date(d: dt.date) -> str:
    return f"{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）"


def render(rows, out_path: Path, season: str = "standard"):
    t = THEMES[season]
    MAIN, LINE, FOOT, BG, ACC = t["main"], t["line"], t["footer"], t["bg"], t["accent"]
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    if season == "standard":
        # 上の飾り線（1本線＋中央に大小3つのひし形）
        d.line([(40, 60), (470, 60)], fill=LINE, width=3)
        d.line([(610, 60), (1040, 60)], fill=LINE, width=3)
        title_w = 1000
    else:
        # 季節版：両端にイラストを置くので、飾り線とタイトルを少し内側に寄せる
        d.line([(220, 60), (470, 60)], fill=LINE, width=3)
        d.line([(610, 60), (860, 60)], fill=LINE, width=3)
        paste_illustrations(img, season)
        d = ImageDraw.Draw(img)
        title_w = 720
    diamond(d, 540, 60, 13, LINE)
    diamond(d, 500, 60, 7, LINE)
    diamond(d, 580, 60, 7, LINE)

    # タイトル
    centered(d, 165, TITLE, fit_font(d, TITLE, title_w, 104), MAIN)

    # 日付の帯
    d.rounded_rectangle([62, 252, 1018, 378], radius=22, fill=MAIN)
    first, last = rows[0][0], rows[-1][0]
    date_s = f"{first.month}/{first.day}（{WEEKDAYS[first.weekday()]}）〜{last.month}/{last.day}（{WEEKDAYS[last.weekday()]}）"
    centered(d, 315, date_s, fit_font(d, date_s, 900, 72), WHITE)

    # サブタイトル（両脇に細い線）
    centered(d, 423, SUBTITLE, font(59), MAIN)
    d.line([(40, 423), (190, 423)], fill=LINE, width=3)
    d.line([(890, 423), (1040, 423)], fill=LINE, width=3)

    # 曜日ごとの行（行数が変わっても全体の高さ 485〜1230 に収める）
    top, bottom = 485, 1232
    n = len(rows)
    row_h = (bottom - top) / n
    f_date = font(30)
    f_dow = font(54)
    # メニュー文字の大きさは全行で同じにする（いちばん長い行が収まる大きさに合わせる）
    size = 46
    all_lines = [s for _, m1, m2 in rows
                 for s in ([closed_text(m1, m2)] if is_closed(m1) else [m1, m2]) if s]
    while size > 28 and any(text_w(d, s, font(size)) > 840 for s in all_lines):
        size -= 2
    f_menu = font(size)
    gap = int(size * 1.25)
    for i, (day, m1, m2) in enumerate(rows):
        y0 = top + i * row_h
        cy = y0 + row_h / 2 - 12
        # 日付と曜日の四角（上に日付、下に曜日）
        d.rounded_rectangle([41, cy - 55, 167, cy + 55], radius=10, fill=ACC)
        centered(d, cy - 27, f"{day.month}/{day.day}", fit_font(d, f"{day.month}/{day.day}", 112, 32), WHITE, cx=104)
        d.line([(60, cy - 4), (148, cy - 4)], fill=WHITE, width=2)
        centered(d, cy + 25, WEEKDAYS[day.weekday()], f_dow, WHITE, cx=104)
        # メニュー
        closed = is_closed(m1)
        lines = [closed_text(m1, m2)] if closed else [s for s in (m1, m2) if s]
        start = cy - gap * (len(lines) - 1) / 2
        for j, s in enumerate(lines):
            left, t_, r_, b = d.textbbox((0, 0), s, font=f_menu)
            d.text((190, start + j * gap - (t_ + b) / 2), s, font=f_menu, fill=ACC if closed else MAIN)
        if i < n - 1:
            rule_with_diamond(d, int(y0 + row_h - 1), 41, 1039, LINE)

    # 注意書き
    d.line([(40, 1245), (1040, 1245)], fill=LINE, width=3)
    centered(d, 1287, NOTE, fit_font(d, NOTE, 1000, 32), ACC)
    d.line([(40, 1318), (1040, 1318)], fill=LINE, width=3)

    # フッター
    d.rectangle([0, 1332, W, H], fill=FOOT)
    logo_path = BASE / "logo.png"
    if logo_path.exists():
        logo = Image.open(logo_path).convert("RGBA")
        lh = 92
        logo = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
        img.paste(logo, (48, 1332 + (H - 1332 - lh) // 2), logo)
    centered(d, 1386, STORES, fit_font(d, STORES, 660, 48), MAIN, cx=710)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=95)


def load_notice(monday: dt.date) -> str:
    """notices.csv に、その週（月曜日の日付）のお知らせがあれば返す。"""
    path = BASE / "notices.csv"
    if not path.exists():
        return ""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for i, r in enumerate(csv.DictReader(fh), start=2):
            try:
                d = dt.date.fromisoformat((r.get("week_start") or "").strip())
            except ValueError:
                sys.exit(f"notices.csv の{i}行目：week_start は 2026-12-21 の形で書いてください")
            if d - dt.timedelta(days=d.weekday()) == monday:
                return (r.get("message") or "").strip()
    return ""


def caption(rows) -> str:
    first, last = rows[0][0], rows[-1][0]
    notice = load_notice(first - dt.timedelta(days=first.weekday()))
    head = f"【今週の日替わり弁当】{first.month}/{first.day}({WEEKDAYS[first.weekday()]})〜{last.month}/{last.day}({WEEKDAYS[last.weekday()]})"
    body = []
    for day, m1, m2 in rows:
        body.append(f"{day.month}/{day.day}({WEEKDAYS[day.weekday()]})")
        if is_closed(m1):
            body.append(f"・{closed_text(m1, m2)}")
        else:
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
            *([notice, ""] if notice else []),
            "※日替わり弁当は平日のみの販売です。",
            "※仕入れ状況等により、内容が変更になる場合があります。",
            "",
            "📍グリーンモール店／マルート店",
            "ご予約・ご注文は、グリーンモール店まで",
            "☎ 076-420-7890",
            "",
            "#食べんまいけ #富山ランチ #富山テイクアウト #ランチ #お弁当 #日替わり弁当",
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
    season = season_of(rows[0][0])
    render(rows, OUT_DIR / "menu.jpg", season)
    (OUT_DIR / "caption.txt").write_text(caption(rows), encoding="utf-8")
    # 投稿前の「今週分かどうか」の確認に使います
    (OUT_DIR / "week_start.txt").write_text(rows[0][0].isoformat(), encoding="utf-8")
    print(
        f"作成しました: {OUT_DIR / 'menu.jpg'} / {OUT_DIR / 'caption.txt'}"
        f"（{rows[0][0]}〜{rows[-1][0]}、{len(rows)}日分、季節={season}。menu.csv 全体は{len(all_rows)}日分）"
    )


if __name__ == "__main__":
    main()
