"""
Equation Blocks — 素材生成スクリプト

盤面上の見た目(ブロックの背景、一方通行の矢印、壁の帯、！マーク)を
CSSのclip-path/gradientで作るのをやめて、あらかじめPNG画像として
書き出しておき、ゲーム側はそれを読み込んで表示する。

なるべく画像の枚数を減らすため：
  - 一方通行は「右向き」の1枚だけを作り、他の3方向はCSSの
    transform（反転・回転）で対応する。
  - 壁の帯も「縦向き」の1枚だけを作り、横向きはCSSのrotateで対応する。
  - 固定ブロックは「赤い枠だけの透明PNG」を1枚作り、ベースの色つき
    ブロック画像の上にCSSの複数background-imageで重ねる
    （ブロックごとに枠つき版を別画像として持たない）。

出力先: ./assets/*.png
実行:   python3 generate_assets.py
"""

import os

from PIL import Image, ImageDraw

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
os.makedirs(OUT_DIR, exist_ok=True)

# ---- カラーパレット（style.cssの --変数 と揃えてある） ----
NUMBER_FILL = (191, 230, 245, 255)   # --number-fill #bfe6f5
SYMBOL_FILL = (251, 233, 160, 255)   # --symbol-fill #fbe9a0
SYMBOL_UNSATISFIED_FILL = (240, 182, 168, 255)  # 未成立の＝：赤みを帯びた色
LETTER_FILL = (221, 208, 247, 255)   # --letter-fill #ddd0f7（文字ブロック＝変数）
FIXED_EDGE = (209, 69, 61, 255)      # --fixed-edge / --wall-edge #d1453d
ONEWAY = (15, 127, 143, 255)         # 一方通行の点線と丸。白い盤面でもはっきり見える濃い青緑
INK_950 = (11, 20, 32, 255)          # --ink-950
DANGER = (224, 85, 75, 255)          # --danger #e0554b
WHITE = (255, 255, 255, 255)

SS = 4  # スーパーサンプリング倍率（縁を滑らかにするため大きく描いてから縮小する）


def save(img: Image.Image, name: str, final_size):
    img = img.resize(final_size, Image.LANCZOS)
    img.save(os.path.join(OUT_DIR, name))
    print(f"saved {name} ({final_size[0]}x{final_size[1]})")


# =========================================================
# 1. 数字・記号ブロックの背景（塗りのみ。枠は別画像を重ねて表現する）
# =========================================================
def make_block_fill(fill, name, final=256):
    size = final * SS
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    radius = int(size * 0.11)
    pad = int(size * 0.03)

    box = [pad, pad, size - pad, size - pad]
    draw.rounded_rectangle(box, radius=radius, fill=fill)

    # 下端に薄い陰影
    shade_h = int(size * 0.10)
    shade = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shade)
    sdraw.rounded_rectangle(
        [pad, size - shade_h - pad, size - pad, size - pad],
        radius=radius,
        fill=(0, 0, 0, 40),
    )
    img.alpha_composite(shade)

    save(img, name, (final, final))


def make_border_overlay(final=256):
    """固定ブロック用の赤い枠だけの透明PNG。塗りの上に重ねて使う。"""
    size = final * SS
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    radius = int(size * 0.11)
    pad = int(size * 0.03)
    border_w = int(size * 0.045)
    box = [pad, pad, size - pad, size - pad]
    draw.rounded_rectangle(box, radius=radius, outline=FIXED_EDGE, width=border_w)
    save(img, "border_fixed.png", (final, final))


# =========================================================
# 2. 一方通行（右向きの1枚だけ作る。他はCSSのtransformで対応）
# =========================================================
def make_oneway(final=(160, 400)):
    """右向きの一方通行：点線の真ん中に、丸で囲んだ矢印（幅0.4マス、高さ1マス）。
       これ1枚を使い回す：left = scaleX(-1)、down = rotate(90deg)、up = rotate(-90deg)。"""
    img = Image.new("RGBA", (final[0] * SS, final[1] * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    u = final[1] * SS / 100  # 1マスを100とした時の1目盛り

    def dot(x, y, r, fill):
        draw.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u], fill=fill)

    def stroke(points, width, fill):  # 両端と角が丸い線
        draw.line([(x * u, y * u) for x, y in points], fill=fill, width=round(width * u))
        for x, y in points:
            dot(x, y, width / 2, fill)

    # 点線。隣の辺に続けて並べても間隔が変わらないように、17ずつの間隔で置く
    for y in (8.5, 25.5, 74.5, 91.5):
        stroke([(20, y - 2), (20, y + 2)], 7, ONEWAY)
    dot(20, 50, 19.5, WHITE)
    dot(20, 50, 16.5, ONEWAY)
    stroke([(11, 50), (28, 50)], 5, WHITE)
    stroke([(21, 42), (29, 50), (21, 58)], 5, WHITE)
    save(img, "oneway.png", final)


# =========================================================
# 3. 壁の帯（縦向きの1枚だけ作る。横向きはCSSのrotateで対応）
# =========================================================
def make_wall(final=(30, 240)):
    w, h = final[0] * SS, final[1] * SS
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    radius = int(min(w, h) * 0.3)
    draw.rounded_rectangle([0, 0, w, h], radius=radius, fill=FIXED_EDGE)
    save(img, "wall.png", final)


# =========================================================
# 4. ！警告バッジ（未成立の＝ブロックの右上に出す）
# =========================================================
def make_warning_badge(final=96):
    size = final * SS
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    draw.ellipse([0, 0, size, size], fill=INK_950)
    ring = int(size * 0.09)
    draw.ellipse([ring, ring, size - ring, size - ring], fill=DANGER)

    cx = size / 2
    stem_w = size * 0.14
    stem_top = size * 0.26
    stem_bottom = size * 0.58
    draw.rounded_rectangle(
        [cx - stem_w / 2, stem_top, cx + stem_w / 2, stem_bottom],
        radius=stem_w / 2,
        fill=WHITE,
    )
    dot_r = size * 0.075
    dot_cy = size * 0.72
    draw.ellipse([cx - dot_r, dot_cy - dot_r, cx + dot_r, dot_cy + dot_r], fill=WHITE)

    save(img, "warning_badge.png", (final, final))


# =========================================================
# 実行
# =========================================================
if __name__ == "__main__":
    make_block_fill(NUMBER_FILL, "block_number.png")
    make_block_fill(SYMBOL_FILL, "block_symbol.png")
    make_block_fill(SYMBOL_UNSATISFIED_FILL, "block_symbol_unsatisfied.png")
    make_block_fill(LETTER_FILL, "block_letter.png")
    make_border_overlay()

    make_oneway()
    make_wall()
    make_warning_badge()

    print("\nAll assets generated in", OUT_DIR)

