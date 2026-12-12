#!/usr/bin/env python3
"""随時投稿（お知らせ・豆知識など）の画像(JPEG)とキャプションを post.txt から作る。

使い方:
    python generate_post.py            # post.txt -> output/post.jpg, output/caption.txt
    python generate_post.py my.txt     # 別の原稿を使う

post.txt の書き方（# で始まる行はメモとして無視されます。キャプションの中のハッシュタグは残ります）:

    テーマ: 冬
    ラベル: お知らせ
    タイトル: 年末年始の営業について
    本文:
    12/31（木）は18時までの営業です
    1/1（金）〜1/3（日）はお休みします
    キャプション:
    （Instagram の文章。改行もそのまま使えます）

・テーマ … 春 / 夏 / 秋 / 冬 / 正月 / 迎春 / お知らせ / 豆知識 / 新商品
・ラベル … 画像のいちばん上に出る小さな札。省略するとテーマに合わせて決まります。
・タイトルが長いときは自動で折り返します。改行したい所に「／」を入れても構いません。
"""
import math
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
OUT_DIR = BASE / "output"
FONT_DIR = Path(os.environ.get("FONT_DIR", BASE / "fonts"))

S = 2                      # 2倍の大きさで描いてから縮小し、線をなめらかにする
W, H = 1080, 1440
FOOT_TOP = 1332            # フッター（ロゴ・店名）の上端
STORES = "グリーンモール店・マルート店"

NOTO_SANS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
]
NOTO_SERIF = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Bold.ttc",
]

# ---------------------------------------------------------------- テーマ
# 色は (R, G, B)。font_title / font_body はフォントファイル名（fonts/ の中）。
THEMES = {
    "春": dict(
        label="お知らせ", bg=(253, 240, 243), panel=(255, 255, 255), title=(150, 60, 90),
        text=(90, 55, 65), accent=(232, 140, 165), accent2=(160, 200, 130), foot=(246, 214, 222),
        label_text=(255, 255, 255),
        font_title="ZenMaruGothic-Bold.ttf", font_body="ZenMaruGothic-Bold.ttf", deco="sakura",
    ),
    "夏": dict(
        label="お知らせ", bg=(232, 246, 250), panel=(255, 255, 255), title=(15, 85, 130),
        text=(30, 60, 80), accent=(60, 165, 205), accent2=(255, 190, 60), foot=(200, 232, 242),
        label_text=(255, 255, 255),
        font_title="MPLUSRounded1c-ExtraBold.ttf", font_body="ZenMaruGothic-Bold.ttf", deco="wave",
    ),
    "秋": dict(
        label="お知らせ", bg=(250, 240, 225), panel=(255, 251, 243), title=(130, 55, 25),
        text=(85, 55, 35), accent=(210, 105, 45), accent2=(200, 160, 40), foot=(236, 212, 180),
        label_text=(255, 255, 255),
        font_title="ZenOldMincho-Bold.ttf", font_body="ZenMaruGothic-Bold.ttf", deco="leaves",
    ),
    "冬": dict(
        label="お知らせ", bg=(30, 50, 90), panel=(255, 255, 255), title=(255, 255, 255),
        text=(35, 50, 80), accent=(150, 195, 235), accent2=(255, 255, 255), foot=(215, 228, 242),
        label_text=(30, 50, 90),
        font_title="ZenMaruGothic-Bold.ttf", font_body="ZenMaruGothic-Bold.ttf", deco="snow",
    ),
    "正月": dict(
        label="謹賀新年", bg=(170, 30, 35), panel=(255, 250, 240), title=(255, 236, 190),
        text=(110, 25, 25), accent=(215, 175, 90), accent2=(255, 236, 190), foot=(240, 222, 180),
        label_text=(120, 20, 20),
        font_title="ZenOldMincho-Bold.ttf", font_body="ZenOldMincho-Bold.ttf", deco="newyear",
    ),
    "迎春": dict(  # 明るい和紙色の正月。ロゴをそのまま置いても映える
        label="", bg=(250, 244, 230), panel=(255, 255, 255), title=(160, 28, 34),
        text=(60, 40, 35), accent=(196, 156, 72), accent2=(200, 40, 50), foot=(240, 226, 192),
        label_text=(255, 255, 255), head=(160, 28, 34), date=(160, 28, 34), note_text=(120, 20, 25),
        normal_fill=(214, 234, 208), normal_text=(30, 95, 45),
        font_title="ZenOldMincho-Bold.ttf", font_body="ZenMaruGothic-Bold.ttf", deco="shogatsu",
    ),
    "お知らせ": dict(
        label="お知らせ", bg=(255, 255, 255), panel=(244, 246, 244), title=(20, 64, 30),
        text=(30, 40, 35), accent=(20, 64, 30), accent2=(209, 105, 82), foot=(233, 216, 170),
        label_text=(255, 255, 255),
        font_title="NOTO_SANS", font_body="NOTO_SANS", deco="notice",
    ),
    "豆知識": dict(
        label="お弁当屋さんの豆知識", bg=(255, 250, 225), panel=(255, 255, 255), title=(75, 60, 40),
        text=(60, 50, 40), accent=(240, 175, 50), accent2=(120, 170, 120), foot=(245, 228, 170),
        label_text=(255, 255, 255),
        font_title="KleeOne-SemiBold.ttf", font_body="KleeOne-SemiBold.ttf", deco="note",
    ),
    "新商品": dict(
        label="NEW 新商品", bg=(255, 214, 70), panel=(255, 255, 255), title=(60, 35, 20),
        text=(60, 40, 25), accent=(225, 70, 55), accent2=(255, 240, 180), foot=(255, 236, 160),
        label_text=(255, 255, 255),
        font_title="MPLUSRounded1c-ExtraBold.ttf", font_body="ZenMaruGothic-Bold.ttf", deco="pop",
    ),
}
ALIASES = {"spring": "春", "summer": "夏", "autumn": "秋", "fall": "秋", "winter": "冬",
           "新年": "正月", "お正月": "正月", "正月（明るい）": "迎春", "初春": "迎春", "notice": "お知らせ", "trivia": "豆知識", "new": "新商品"}

# ---------------------------------------------------------------- フォント
_font_cache = {}


def _first_existing(paths):
    for p_ in paths:
        if p_ and Path(p_).exists():
            return p_
    return None


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    key = (name, size)
    if key in _font_cache:
        return _font_cache[key]
    path = None
    if name not in ("NOTO_SANS", "NOTO_SERIF"):
        f_ = FONT_DIR / name
        if f_.exists():
            path = str(f_)
        else:
            print(f"注意: フォント {name} が見つからないため、標準のフォントを使います。")
    if path is None:
        serif = name == "NOTO_SERIF" or "Mincho" in name
        path = _first_existing(NOTO_SERIF if serif else NOTO_SANS) or _first_existing(NOTO_SANS)
    if path is None:
        sys.exit("日本語フォントが見つかりません。fonts-noto-cjk を入れてください。")
    f = None
    if path.endswith(".ttc"):
        for index in range(10):  # .ttc の中から日本語(JP)の字形を選ぶ
            try:
                c = ImageFont.truetype(path, size, index=index)
            except OSError:
                break
            if "JP" in " ".join(c.getname()):
                f = c
                break
    f = f or ImageFont.truetype(path, size)
    _font_cache[key] = f
    return f


# ---------------------------------------------------------------- 原稿の読み込み
KEYS = {"画像": "image", "テーマ": "theme", "ラベル": "label", "タイトル": "title", "本文": "body", "キャプション": "caption"}


def load_post(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"{path.name} が見つかりません。")
    data = {"image": "", "theme": "", "label": None, "title": "", "body": [], "caption": []}
    section = None
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.rstrip()
        if section != "caption" and line.lstrip().startswith("#"):
            continue  # メモ行（キャプションの中ではハッシュタグなので残す）
        head = line.replace("：", ":").split(":", 1)
        k = head[0].strip()
        if len(head) == 2 and k in KEYS and (section != "caption" or k == "キャプション"):
            key, value = KEYS[k], head[1].strip()
            if key in ("body", "caption"):
                section = key
                if value:
                    data[key].append(value)
            else:
                section = None
                data[key] = value
            continue
        if section:
            data[section].append(line)

    theme = ALIASES.get(data["theme"].lower(), data["theme"]) or "お知らせ"
    if theme not in THEMES:
        sys.exit(f"テーマ「{data['theme']}」はありません。使えるテーマ: {' / '.join(THEMES)}")
    data["theme"] = theme
    if data["label"] is None:
        data["label"] = THEMES[theme]["label"]
    if not data["title"] and not data["image"]:
        sys.exit("タイトルが空です。")
    data["body"] = _trim(data["body"])
    data["caption"] = "\n".join(_trim(data["caption"])).strip()
    if not data["caption"]:
        sys.exit("キャプションが空です。")
    if len(data["caption"]) > 2200:
        sys.exit(f"キャプションが長すぎます（{len(data['caption'])}文字。Instagram は2200文字まで）。")
    return data


def _trim(lines):
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


# ---------------------------------------------------------------- 文字の折り返し
NO_START = set("、。，．・：；？！ー）」』】〉》〕］｝〜ゝゞぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ%)]!?,.")
NO_END = set("（「『【〈《〔［｛([")


def wrap(draw, text: str, f, max_w: float):
    """日本語を1文字ずつ詰めて折り返す（句読点が行頭に来ないようにする）。"""
    lines, cur = [], ""
    for ch in text:
        if not cur or draw.textlength(cur + ch, font=f) <= max_w:
            cur += ch
            continue
        if ch in NO_START:              # 句読点は前の行にぶら下げる
            cur += ch
            continue
        if cur[-1] in NO_END:           # 開きカッコは次の行へ送る
            lines.append(cur[:-1])
            cur = cur[-1] + ch
            continue
        lines.append(cur)
        cur = ch
    if cur:
        lines.append(cur)
    return lines


def balanced_wrap(draw, text, f, max_w):
    """行の長さがなるべくそろうように折り返す（最後の行だけ極端に短い、を避ける）。"""
    n = len(wrap(draw, text, f, max_w))
    if n <= 1:
        return [text]
    target = draw.textlength(text, font=f) / n
    for k in range(40):
        lines = wrap(draw, text, f, min(max_w, target * (1 + k * 0.02)))
        if len(lines) <= n:
            return lines
    return wrap(draw, text, f, max_w)


def ink_bbox(s, f):
    pad = 20
    m = Image.new("L", (int(f.getlength(s)) + pad * 2 + f.size, f.size * 2 + pad * 2), 0)
    ImageDraw.Draw(m).text((pad, pad), s, font=f, fill=255)
    l, t, r, b = m.getbbox() or (pad, pad, pad + 1, pad + 1)
    return l - pad, t - pad, r - pad, b - pad


def draw_center(d, cx, cy, s, f, fill):
    l, t, r, b = ink_bbox(s, f)
    d.text((cx - (l + r) / 2, cy - (t + b) / 2), s, font=f, fill=fill)


# ---------------------------------------------------------------- 飾り
def p(*v):
    """1080x1440 の座標を、描画用(2倍)の座標にする。"""
    return [x * S for x in v]


def flower(d, cx, cy, r, color, center):
    for i in range(5):
        a = math.radians(i * 72 - 90)
        x, y = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
        d.ellipse(p(x - r * 0.48, y - r * 0.48, x + r * 0.48, y + r * 0.48), fill=color)
    d.ellipse(p(cx - r * 0.2, cy - r * 0.2, cx + r * 0.2, cy + r * 0.2), fill=center)


def leaf(img, cx, cy, size, angle, color):
    layer = Image.new("RGBA", (size * 2 * S, size * 2 * S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    w = size * S
    ld.ellipse([w * 0.55, w * 0.15, w * 1.45, w * 1.85], fill=color + (255,))
    ld.line([w, w * 0.1, w, w * 1.95], fill=(255, 255, 255, 170), width=max(2, S * 2))
    layer = layer.rotate(angle, resample=Image.BICUBIC, expand=False)
    img.paste(layer, (int((cx - size) * S), int((cy - size) * S)), layer)


def snowflake(d, cx, cy, r, color, width=3):
    for i in range(3):
        a = math.radians(i * 60)
        dx, dy = math.cos(a) * r, math.sin(a) * r
        d.line(p(cx - dx, cy - dy, cx + dx, cy + dy), fill=color, width=width * S)
    d.ellipse(p(cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18), fill=color)


def star_burst(d, cx, cy, r_out, r_in, n, color):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(i * 180 / n - 90)
        pts += p(cx + math.cos(a) * r, cy + math.sin(a) * r)
    d.polygon(pts, fill=color)


# ---------------------------------------------------------------- 正月のイラスト
PINE = (40, 110, 60)
PINE_D = (25, 80, 45)
BAMBOO = (90, 160, 80)
BAMBOO_D = (60, 125, 60)
UME = (215, 50, 70)
GOLD = (196, 156, 72)


def pine_sprig(d, cx, cy, r):
    """松の葉のかたまり（扇形に広がる針葉）。"""
    for k in range(-6, 7):
        a = math.radians(-90 + k * 14)
        d.line(p(cx, cy, cx + math.cos(a) * r, cy + math.sin(a) * r * 0.75), fill=PINE, width=5 * S)
    d.ellipse(p(cx - r * 0.35, cy - r * 0.25, cx + r * 0.35, cy + r * 0.15), fill=PINE_D)


def kadomatsu(img, d, cx, bottom):
    """門松（竹・松・梅）。cx は中心、bottom は鉢の下端。"""
    pot_top = bottom - 105
    # 竹（斜めに切った3本）
    for dx, h, w in [(-34, 250, 36), (0, 310, 40), (34, 220, 36)]:
        x0, x1 = cx + dx - w / 2, cx + dx + w / 2
        top = pot_top - h
        cut = 34
        d.polygon(p(x0, top + cut, x1, top, x1, pot_top + 10, x0, pot_top + 10), fill=BAMBOO)
        d.line(p(x0 + 6, top + cut, x0 + 6, pot_top), fill=BAMBOO_D, width=3 * S)
        d.polygon(p(x0, top + cut, x1, top, x1 - 6, top + 8, x0 + 4, top + cut + 2), fill=(225, 235, 190))
        for ny in range(int(top + cut + 70), int(pot_top), 90):  # 節
            d.line(p(x0, ny, x1, ny), fill=BAMBOO_D, width=3 * S)
    # 松
    for sx, sy, r in [(cx - 58, pot_top - 16, 48), (cx + 60, pot_top - 20, 46), (cx, pot_top - 34, 42),
                      (cx - 34, pot_top - 58, 36), (cx + 36, pot_top - 64, 34)]:
        pine_sprig(d, sx, sy, r)
    # 梅
    for fx, fy, r in [(cx - 72, pot_top - 58, 19), (cx + 76, pot_top - 50, 17), (cx - 8, pot_top - 80, 15)]:
        flower(d, fx, fy, r, UME, (255, 230, 140))
    # 鉢（わら巻き）
    w = 160
    d.rounded_rectangle(p(cx - w / 2, pot_top, cx + w / 2, bottom), radius=14 * S, fill=(214, 180, 115))
    for k in range(1, 12):
        x = cx - w / 2 + k * w / 12
        d.line(p(x, pot_top + 4, x, bottom - 4), fill=(190, 150, 90), width=2 * S)
    for yy in (pot_top + 28, bottom - 30):
        d.rectangle(p(cx - w / 2, yy - 7, cx + w / 2, yy + 7), fill=(120, 80, 40))


def kagami_mochi(d, cx, bottom):
    """鏡餅（三方・紙・餅2段・だいだい）。"""
    # 三方
    d.polygon(p(cx - 70, bottom, cx + 70, bottom, cx + 56, bottom - 40, cx - 56, bottom - 40), fill=(215, 175, 110))
    d.ellipse(p(cx - 16, bottom - 32, cx + 16, bottom - 8), fill=(180, 135, 70))
    d.rectangle(p(cx - 85, bottom - 58, cx + 85, bottom - 40), fill=(225, 188, 125))
    # 紙（四方紅）
    d.polygon(p(cx - 80, bottom - 58, cx, bottom - 82, cx + 80, bottom - 58, cx, bottom - 50), fill=(200, 40, 50))
    d.polygon(p(cx - 70, bottom - 59, cx, bottom - 77, cx + 70, bottom - 59, cx, bottom - 54), fill=(255, 255, 255))
    # 餅
    outline = (215, 205, 190)
    d.ellipse(p(cx - 72, bottom - 122, cx + 72, bottom - 60), fill=(255, 255, 255), outline=outline, width=3 * S)
    d.ellipse(p(cx - 54, bottom - 165, cx + 54, bottom - 112), fill=(255, 255, 255), outline=outline, width=3 * S)
    # だいだい
    d.ellipse(p(cx - 24, bottom - 200, cx + 24, bottom - 156), fill=(240, 140, 30))
    d.ellipse(p(cx + 2, bottom - 212, cx + 34, bottom - 194), fill=PINE)


def hagoita(img, cx, cy):
    """羽子板と羽根（少し傾けて置く）。"""
    L = 300
    layer = Image.new("RGBA", (L * S, L * S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    q = lambda *v: [x * S for x in v]
    m = L / 2
    # 板
    ld.rounded_rectangle(q(m - 48, 20, m + 48, 190), radius=22 * S, fill=(160, 28, 34))
    ld.rounded_rectangle(q(m - 40, 28, m + 40, 182), radius=18 * S, outline=GOLD + (255,), width=3 * S)
    for k, yy in enumerate(range(60, 180, 34)):  # 金の模様
        ld.arc(q(m - 26, yy - 20, m + 26, yy + 20), 180, 360, fill=GOLD + (255,), width=3 * S)
    ld.ellipse(q(m - 18, 34, m + 18, 70), fill=(255, 255, 255, 255))
    ld.ellipse(q(m - 10, 42, m + 10, 62), fill=UME + (255,))
    # 柄
    ld.rounded_rectangle(q(m - 14, 186, m + 14, 270), radius=8 * S, fill=(205, 160, 95))
    layer = layer.rotate(-22, resample=Image.BICUBIC)
    img.paste(layer, (int((cx - m - 20) * S), int((cy - m + 10) * S)), layer)
    # 羽根
    d = ImageDraw.Draw(img)
    hx, hy = cx + 70, cy - 70
    for ang, col in [(-60, (230, 60, 80)), (-90, (60, 150, 90)), (-120, (240, 190, 40))]:
        a = math.radians(ang)
        ex, ey = hx + math.cos(a) * 46, hy + math.sin(a) * 46
        d.polygon(p(hx - 5, hy, ex - 9, ey, ex + 9, ey, hx + 5, hy), fill=col)
    d.ellipse(p(hx - 11, hy - 4, hx + 11, hy + 18), fill=(30, 25, 25))


def stamp(img, draw_fn, src, cx, bottom, height):
    """draw_fn で透明な紙に描いた絵の src 範囲を切り出し、高さ height に縮めて (cx, bottom) に置く。"""
    layer = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    draw_fn(layer, ImageDraw.Draw(layer))
    part = layer.crop(tuple(v * S for v in src))
    bb = part.getbbox()
    if not bb:
        return
    part = part.crop(bb)
    h = int(height * S)
    w = int(part.width * h / part.height)
    part = part.resize((w, h), Image.LANCZOS)
    img.paste(part, (int(cx * S - w / 2), int(bottom * S - h)), part)


def decorate(img, d, t):
    a, a2, name = t["accent"], t["accent2"], t["deco"]
    if name == "sakura":
        for cx, cy, r in [(70, 80, 70), (190, 40, 40), (1010, 110, 80), (900, 50, 36),
                          (40, 1230, 50), (1040, 1250, 62), (960, 1300, 30), (130, 1300, 28)]:
            flower(d, cx, cy, r, a, (255, 230, 120))
        for cx, cy in [(300, 95), (780, 70), (60, 640), (1030, 700)]:
            d.ellipse(p(cx - 10, cy - 6, cx + 10, cy + 6), fill=a)
    elif name == "wave":
        d.ellipse(p(900, -80, 1140, 160), fill=a2)
        for k, col in enumerate([a, (140, 205, 228)]):
            base = 1260 + k * 30
            pts = [0, FOOT_TOP * S]
            for x in range(0, W + 10, 10):
                pts += p(x, base + math.sin((x / W) * math.pi * 4 + k) * 18)
            pts += [W * S, FOOT_TOP * S]
            d.polygon(pts, fill=col)
    elif name == "leaves":
        cols = [a, a2, (180, 60, 40)]
        for i, (cx, cy, sz, ang) in enumerate([(70, 70, 60, 30), (180, 40, 40, -20), (1010, 80, 64, -35),
                                               (900, 45, 38, 60), (60, 1250, 50, 110), (1020, 1260, 56, -110),
                                               (930, 1295, 34, 20)]):
            leaf(img, cx, cy, sz, ang, cols[i % 3])
    elif name == "snow":
        for cx, cy, r in [(80, 80, 40), (200, 150, 22), (1000, 90, 46), (880, 170, 20),
                          (60, 1230, 30), (1020, 1250, 36), (540, 70, 16), (330, 50, 14), (720, 130, 14)]:
            snowflake(d, cx, cy, r, a2 if r > 25 else a)
        for cx, cy in [(130, 400), (980, 420), (40, 900), (1050, 950), (420, 1290), (700, 1300)]:
            d.ellipse(p(cx - 6, cy - 6, cx + 6, cy + 6), fill=a)
    elif name == "newyear":
        d.rectangle(p(24, 24, W - 24, FOOT_TOP - 24), outline=a, width=6 * S)
        d.rectangle(p(40, 40, W - 40, FOOT_TOP - 40), outline=a, width=2 * S)
        for cx, cy in [(40, 40), (W - 40, 40), (40, FOOT_TOP - 40), (W - 40, FOOT_TOP - 40)]:
            d.ellipse(p(cx - 18, cy - 18, cx + 18, cy + 18), fill=a)
        for k in range(3):  # 青海波ふうの半円
            r = 70 - k * 20
            d.arc(p(540 - r, 1290 - r, 540 + r, 1290 + r), 180, 360, fill=a, width=4 * S)
    elif name == "shogatsu":
        gold, red = a, a2
        # うすい青海波の地紋
        light = _mix(t["bg"], gold, 0.22)
        for row, y in enumerate(range(0, H + 60, 36)):
            off = 36 if row % 2 else 0
            for x in range(-72 + off, W + 72, 72):
                for k in range(3):
                    r = 36 - k * 11
                    d.arc(p(x - r, y - r, x + r, y + r), 180, 360, fill=light, width=2 * S)
        # 金の二重の枠
        d.rectangle(p(20, 20, W - 20, H - 20), outline=gold, width=6 * S)
        d.rectangle(p(34, 34, W - 34, H - 34), outline=gold, width=2 * S)
        # 正月のイラスト（左に門松、右に鏡餅と羽子板）
        # 大きく描いてから縮めて置く（大きさは高さで指定）
        stamp(img, lambda im, dd: kadomatsu(im, dd, 150, 560), (20, 110, 280, 565), 140, 515, 190)
        stamp(img, lambda im, dd: kagami_mochi(dd, 150, 260), (60, 40, 240, 265), 945, 215, 135)
        stamp(img, lambda im, dd: hagoita(im, 150, 200), (30, 30, 300, 330), 950, 500, 150)
        flower(d, 80, 80, 34, a2, (255, 236, 160))
        flower(d, 135, 62, 20, gold, a2)
    elif name == "notice":
        d.rectangle(p(0, 0, W, 22), fill=a)
        d.rectangle(p(0, 22, W, 32), fill=a2)
    elif name == "note":
        cx, cy = 960, 120  # 電球
        d.ellipse(p(cx - 48, cy - 60, cx + 48, cy + 36), fill=a)
        d.rectangle(p(cx - 22, cy + 30, cx + 22, cy + 62), fill=(150, 140, 120))
        for i in range(5):
            ang = math.radians(-160 + i * 35)
            d.line(p(cx + math.cos(ang) * 70, cy - 12 + math.sin(ang) * 70,
                     cx + math.cos(ang) * 92, cy - 12 + math.sin(ang) * 92), fill=a, width=5 * S)
    elif name == "pop":
        for y in range(30, FOOT_TOP, 70):
            for x in range(30 + (35 if (y // 70) % 2 else 0), W, 70):
                d.ellipse(p(x - 7, y - 7, x + 7, y + 7), fill=a2)


# ---------------------------------------------------------------- 描画
def draw_label(d, t, label, y=150):
    fl = font(t["font_body"], 44 * S)
    lw = d.textlength(label, font=fl) / S + 80
    if t["deco"] == "pop":
        star_burst(d, 540, y, max(lw / 2 + 40, 150), max(lw / 2 + 10, 125), 18, t["accent"])
    else:
        d.rounded_rectangle(p(540 - lw / 2, y - 40, 540 + lw / 2, y + 40), radius=40 * S, fill=t["accent"])
    draw_center(d, 540 * S, y * S, label, fl, t["label_text"])


def draw_title(d, t, title, top=230, bottom=520):
    # まず1行（「／」で区切った所は別の行）に収まる大きさを探し、無理なら行の長さをそろえて折り返す
    parts = [s.strip() for s in title.split("／") if s.strip()]
    lines, size = None, 110
    while size >= 78:
        ft = font(t["font_title"], size * S)
        if all(d.textlength(s, font=ft) <= 920 * S for s in parts) and len(parts) * size * 1.3 <= bottom - top:
            lines = parts
            break
        size -= 4
    if lines is None:
        size = 100
        while True:
            ft = font(t["font_title"], size * S)
            lines = [ln for part in parts for ln in balanced_wrap(d, part, ft, 920 * S)]
            if len(lines) * size * 1.3 <= bottom - top or size <= 50:
                break
            size -= 4
    line_h = size * 1.3
    cy0 = (top + bottom) / 2 - line_h * (len(lines) - 1) / 2
    for i, ln in enumerate(lines):
        draw_center(d, 540 * S, (cy0 + i * line_h) * S, ln, ft, t["title"])


# ---------------------------------------------------------------- 日程表
TABLE_SEP = ("｜", "|")


def is_table_row(line: str) -> bool:
    return any(sep in line for sep in TABLE_SEP)


def split_row(line: str):
    return [c.strip() for c in line.replace("|", "｜").split("｜")]


def _mix(c1, c2, k):
    return tuple(int(a * (1 - k) + b * k) for a, b in zip(c1, c2))


def _dark(c):
    return (c[0] * 299 + c[1] * 587 + c[2] * 114) / 1000 < 128


def fit_font(d, name, text, max_w, start, minimum=22):
    size = start
    while size > minimum:
        f = font(name, size * S)
        if d.textlength(text, font=f) <= max_w * S:
            return f
        size -= 2
    return font(name, minimum * S)


HOLIDAY_RED = (200, 55, 50)
SAT_BLUE = (40, 100, 200)
SUN_RED = (205, 50, 50)


def draw_schedule(d, t, body, box=(60, 595, 1020, 1235)):
    """本文に「｜」で区切った行があれば、日程表として大きく描く。

    1行目は見出し（いちばん左は空でよい）。2行目からは「日付｜内容｜内容…」。
    「休」を含むマスは赤、「通常」を含むマスは無地、それ以外（時短など）は色付きで目立たせます。
    表の後ろに書いた普通の行は、表の下に帯で表示します。
    """
    rows = [split_row(ln) for ln in body if ln.strip() and is_table_row(ln)]
    notes = [ln.strip() for ln in body if ln.strip() and not is_table_row(ln)]
    n_cols = max(len(r) for r in rows)
    rows = [r + [""] * (n_cols - len(r)) for r in rows]
    header, data = rows[0], rows[1:]

    d.rounded_rectangle(p(*box), radius=32 * S, fill=t["panel"])
    pad = 24
    x0, x1 = box[0] + pad, box[2] - pad
    note_h = 96 if notes else 0
    y0, y1 = box[1] + pad, box[3] - pad - note_h
    date_w = 300 if n_cols <= 3 else 230
    col_w = (x1 - x0 - date_w) / (n_cols - 1)
    head_h = 78
    row_h = (y1 - y0 - head_h) / max(len(data), 1)

    head_fill = t.get("head") or (t["bg"] if _dark(t["bg"]) else t["title"])
    if not _dark(head_fill):
        head_fill = t["text"]
    date_col = t.get("date", head_fill)
    body_font = t["font_body"]
    gap = 6

    # 見出し
    d.rounded_rectangle(p(x0, y0, x1, y0 + head_h - gap), radius=18 * S, fill=head_fill)
    for i, cell in enumerate(header):
        if not cell:
            continue
        cx = x0 + (date_w / 2 if i == 0 else date_w + col_w * (i - 0.5))
        w = (date_w if i == 0 else col_w) - 20
        draw_center(d, cx * S, (y0 + (head_h - gap) / 2) * S, cell, fit_font(d, body_font, cell, w, 40), (255, 255, 255))
    # 見出しの列の間に白い区切り線
    for i in range(1, n_cols):
        sx = x0 + date_w + col_w * (i - 1)
        d.line(p(sx, y0 + 14, sx, y0 + head_h - gap - 14), fill=(255, 255, 255), width=3 * S)

    # 日付の行
    for r, row in enumerate(data):
        top = y0 + head_h + r * row_h
        cy = top + (row_h - gap) / 2
        if r % 2 == 0:
            d.rounded_rectangle(p(x0, top, x1, top + row_h - gap), radius=14 * S, fill=_mix(t["panel"], t["accent"], 0.10))
        # 日付（曜日は小さく、土日は色を変える）
        date = row[0]
        main, wd = date, ""
        for open_ in ("（", "("):
            if open_ in date:
                main, wd = date.split(open_, 1)
                wd = "（" + wd.rstrip("）)") + "）"
                break
        fm = fit_font(d, "NOTO_SANS", main, date_w * 0.62, 60)
        fw = font(body_font, 32 * S)
        mw = d.textlength(main, font=fm) / S
        # 日付の右端をそろえる（曜日は日付のすぐ右）
        sx = x0 + date_w * 0.70 - mw
        l, tt, rr, b = ink_bbox(main, fm)
        d.text((sx * S, cy * S - (tt + b) / 2), main, font=fm, fill=date_col)
        if wd:
            wcol = SAT_BLUE if "土" in wd else SUN_RED if ("日" in wd or "祝" in wd) else t["text"]
            l2, t2, r2, b2 = ink_bbox(wd, fw)
            d.text(((sx + mw) * S, cy * S + (b - tt) / 2 - b2), wd, font=fw, fill=wcol)
        # 各列のマス
        for i, cell in enumerate(row[1:], start=1):
            if not cell:
                continue
            cx0 = x0 + date_w + col_w * (i - 1) + 8
            cx1 = cx0 + col_w - 16
            ccx = (cx0 + cx1) / 2
            if "休" in cell:
                fill, col = HOLIDAY_RED, (255, 255, 255)
            elif "通常" in cell:
                fill = t.get("normal_fill") or _mix(t["panel"], t["text"], 0.10)
                col = t.get("normal_text") or t["text"]
            else:
                fill, col = _mix(t["accent"], (255, 255, 255), 0.35), head_fill
            if fill:
                d.rounded_rectangle(p(cx0, top + 8, cx1, top + row_h - gap - 8), radius=16 * S, fill=fill)
            draw_center(d, ccx * S, cy * S, cell, fit_font(d, body_font, cell, cx1 - cx0 - 24, 44), col)

    # 表の下のお知らせ（帯）
    if notes:
        text = "　".join(notes)
        ny0, ny1 = box[3] - pad - note_h + 14, box[3] - pad
        d.rounded_rectangle(p(x0, ny0, x1, ny1), radius=(ny1 - ny0) / 2 * S, fill=t["accent"])
        draw_center(d, 540 * S, (ny0 + ny1) / 2 * S, text, fit_font(d, body_font, text, x1 - x0 - 60, 42),
                    t.get("note_text") or (head_fill if not _dark(t["accent"]) else (255, 255, 255)))


def draw_body(d, t, body):
    # 短い文ばかりなら、折り返さずに収まる大きさで中央揃え。長い文があれば左揃えで折り返す。
    note = t["deco"] == "note"
    box = (70, 590, 1010, 1230) if note else (90, 600, 990, 1220)
    if not note:
        d.rounded_rectangle(p(*box), radius=36 * S, fill=t["panel"])
    inner_w = (box[2] - box[0] - 100) * S
    avail_h = box[3] - box[1] - 80
    center, flat = False, None
    if not note:
        size = 58
        while size >= 40:
            fb = font(t["font_body"], size * S)
            line_h = size * 1.6
            if all(d.textlength(s, font=fb) <= inner_w for s in body) and len(body) * line_h <= avail_h:
                center, flat = True, body
                break
            size -= 2
    if flat is None:
        size = 50
        while True:
            fb = font(t["font_body"], size * S)
            flat = []
            for para in body:
                flat += wrap(d, para, fb, inner_w) if para.strip() else [""]
            line_h = size * 1.65
            if len(flat) * line_h <= avail_h or size <= 28:
                break
            size -= 2
    top = (box[1] + box[3]) / 2 - line_h * (len(flat) - 1) / 2
    if note:  # ノートの罫線を、文字の行に合わせて引く
        first = top + line_h / 2
        k = math.floor((first - box[1]) / line_h)
        y = first - k * line_h
        while y <= box[3]:
            d.line(p(box[0], y, box[2], y), fill=(235, 220, 170), width=2 * S)
            y += line_h
    for i, ln in enumerate(flat):
        if not ln:
            continue
        yy = (top + i * line_h) * S
        if center:
            draw_center(d, 540 * S, yy, ln, fb, t["text"])
        else:
            l, tt, r, b = ink_bbox(ln, fb)
            d.text(((box[0] + 50) * S, yy - (tt + b) / 2), ln, font=fb, fill=t["text"])


def paste_logo(img, d, cx, cy, height, plate=True):
    """ロゴを (cx, cy) を中心に置く。plate=True なら白い台紙の上に置いて、どの背景でも見えるようにする。"""
    logo_path = BASE / "logo.png"
    if not logo_path.exists():
        return
    logo = Image.open(logo_path).convert("RGBA")
    lh = int(height * S)
    logo = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
    lw = logo.width / S
    if plate:
        px, py = 34, 18
        d.rounded_rectangle(p(cx - lw / 2 - px, cy - height / 2 - py, cx + lw / 2 + px, cy + height / 2 + py),
                            radius=28 * S, fill=(255, 255, 255))
    img.paste(logo, (int((cx - lw / 2) * S), int((cy - height / 2) * S)), logo)


def render(post: dict, out_path: Path):
    t = THEMES[post["theme"]]
    img = Image.new("RGB", (W * S, H * S), t["bg"])
    d = ImageDraw.Draw(img)
    decorate(img, d, t)
    d = ImageDraw.Draw(img)
    schedule = any(is_table_row(ln) for ln in post["body"])

    if schedule:
        # 日程表の投稿: フッターを使わず、ロゴを上に大きく置いて、表を下まで広げる
        paste_logo(img, d, 540, 120, 140, plate=_dark(t["bg"]))
        if post["label"].strip():
            label_y, title_box, line_y = 250, (295, 505), 535
        else:
            label_y, title_box, line_y = 0, (235, 500), 535
    else:
        label_y, title_box, line_y = 150, (230, 520), 555

    if post["label"].strip():
        draw_label(d, t, post["label"].strip(), label_y)
    draw_title(d, t, post["title"], *title_box)

    # 区切り
    d.line(p(340, line_y, 500, line_y), fill=t["accent"], width=4 * S)
    d.line(p(580, line_y, 740, line_y), fill=t["accent"], width=4 * S)
    d.ellipse(p(530, line_y - 10, 550, line_y + 10), fill=t["accent"])

    if schedule:
        draw_schedule(d, t, post["body"], box=(60, 575, 1020, 1395))
    else:
        if post["body"]:
            draw_body(d, t, post["body"])
        # フッター（ロゴ・店名）
        d.rectangle(p(0, FOOT_TOP, W, H), fill=t["foot"])
        paste_logo(img, d, 48 + 145, (FOOT_TOP + H) / 2, 92, plate=False)
        draw_center(d, 710 * S, 1386 * S, STORES, font("NOTO_SANS", 48 * S), (20, 64, 30))

    out = img.resize((W, H), Image.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, "JPEG", quality=95)


def use_image(src: Path, out_path: Path):
    """Canva などで作った画像をそのまま投稿用にする（JPEG に変換。縦横比は Instagram の範囲に収める）。"""
    if not src.exists():
        sys.exit(f"画像 {src.name} が見つかりません。リポジトリに置いた場所を「画像:」に書いてください。")
    img = Image.open(src).convert("RGB")
    ratio = img.width / img.height
    if not 0.8 <= ratio <= 1.91:  # Instagram のフィード投稿は 4:5〜1.91:1
        sys.exit(f"画像の縦横比 {img.width}x{img.height} は Instagram に投稿できません（4:5〜1.91:1）。")
    if img.width > 1440:
        img = img.resize((1440, round(img.height * 1440 / img.width)), Image.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=95)


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "post.txt"
    post = load_post(src)
    if post["image"]:
        use_image(BASE / post["image"], OUT_DIR / "post.jpg")
        print(f"画像: {post['image']} をそのまま使います。")
    else:
        render(post, OUT_DIR / "post.jpg")
        print(f"テーマ: {post['theme']} / タイトル: {post['title']}")
    (OUT_DIR / "caption.txt").write_text(post["caption"] + "\n", encoding="utf-8")
    print("output/post.jpg と output/caption.txt を作りました。")


if __name__ == "__main__":
    main()
