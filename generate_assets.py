"""
Equation Blocks — 素材生成スクリプト

盤面上の見た目(ブロックの背景、一方通行の帯、壁の帯、！マーク)を
CSSのclip-path/gradientで作るのをやめて、あらかじめPNG画像として
書き出しておき、ゲーム側はそれを読み込んで表示する。

なるべく画像の枚数を減らすため：
  - 一方通行の帯は「右向き」の1枚だけを作り、他の3方向はCSSの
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
ONEWAY = (87, 199, 212, 255)         # --oneway #57c7d4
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
# 2. 一方通行の帯（右向きの1枚だけ作る。他はCSSのtransformで対応）
#    端は直線・中央だけ曲がる。両端ティール→中央黒のグラデーション。
# =========================================================
def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


def gradient_column(height, stops):
    """縦方向グラデーションの1列ぶんのRGBAリストを作る。stops = [(pos0-1, color), ...]"""
    colors = []
    for y in range(height):
        t = y / max(1, height - 1)
        for i in range(len(stops) - 1):
            p0, c0 = stops[i]
            p1, c1 = stops[i + 1]
            if p0 <= t <= p1:
                local_t = 0 if p1 == p0 else (t - p0) / (p1 - p0)
                colors.append(lerp(c0, c1, local_t))
                break
        else:
            colors.append(stops[-1][1])
    return colors


STOPS = [(0.0, ONEWAY), (0.32, ONEWAY), (0.5, INK_950), (0.68, ONEWAY), (1.0, ONEWAY)]


def make_arrow(final=(60, 240)):
    """右向きの縦長の帯（幅12px相当、高さ=1マス）。これ1枚を使い回す：
       left = scaleX(-1)、down = rotate(90deg)、up = rotate(-90deg)。"""
    w, h = final[0] * SS, final[1] * SS
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    col_colors = gradient_column(h, STOPS)
    for y, c in enumerate(col_colors):
        ImageDraw.Draw(grad).line([(0, y), (w, y)], fill=c)

    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)

    def pt(px, py):
        return (px / 100 * w, py / 100 * h)

    points = [
        pt(25, 0), pt(75, 0), pt(75, 32), pt(100, 50), pt(75, 68), pt(75, 100),
        pt(25, 100), pt(25, 68), pt(50, 50), pt(25, 32),
    ]
    md.polygon(points, fill=255)

    img = Image.composite(grad, img, mask)
    save(img, "arrow.png", final)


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

    make_arrow()
    make_wall()
    make_warning_badge()

    print("\nAll assets generated in", OUT_DIR)

