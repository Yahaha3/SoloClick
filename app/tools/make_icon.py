"""
点了么 · PUNCH 图标生成器
---------------------------
沿用界面的三色与零圆角：纸白 #EAE8E1 / 墨黑 #0D0D0D / 信号橙 #FF4B0A。

    python app/tools/make_icon.py            # 生成 app/assets/dianleme.ico + 预览 PNG
    python app/tools/make_icon.py preview    # 只在 _icopreview/ 下出候选方案
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "app" / "assets"
PREVIEW = ROOT / "_icopreview"

INK = (13, 13, 13, 255)
PAPER = (234, 232, 225, 255)
SIG = (255, 75, 10, 255)

BASE = 1024
FONT = "C:/Windows/Fonts/ariblk.ttf"  # Arial Black，和 Archivo Black 的骨架最接近


def _canvas(bg):
    img = Image.new("RGBA", (BASE, BASE), bg)
    return img, ImageDraw.Draw(img)


def _glyph(draw, ch, size, color, cx=BASE // 2, cy=BASE // 2):
    font = ImageFont.truetype(FONT, size)
    l, t, r, b = draw.textbbox((0, 0), ch, font=font)
    draw.text((cx - (r - l) / 2 - l, cy - (b - t) / 2 - t), ch, font=font, fill=color)


def variant_glyph():
    """墨底 + 纸白 S + 右下角信号橙方块（点题 PUNCH 的方形色块）"""
    img, d = _canvas(INK)
    _glyph(d, "S", 652, PAPER, cx=BASE // 2 - 42, cy=BASE // 2 - 62)
    d.rectangle([726, 726, 932, 932], fill=SIG)
    return img


def variant_click():
    """墨底 + 纸白圆环 + 橙点：一次「点下去」的落点，也是列表里那颗孔位"""
    img, d = _canvas(INK)
    d.ellipse([150, 150, 874, 874], outline=PAPER, width=126)
    d.ellipse([362, 362, 662, 662], fill=SIG)
    return img


def variant_switch():
    """墨底 + 纸白方框轨道 + 橙块开关：单项启停的直接转译"""
    img, d = _canvas(INK)
    d.rectangle([128, 332, 896, 692], outline=PAPER, width=72)
    d.rectangle([560, 404, 824, 620], fill=SIG)
    d.rectangle([272, 464, 344, 560], fill=PAPER)
    return img


def variant_plate():
    """纸白底 + 墨黑 S + 橙方块：浅色任务栏下更稳"""
    img, d = _canvas(PAPER)
    d.rectangle([0, 0, BASE - 1, BASE - 1], outline=INK, width=64)
    _glyph(d, "S", 560, INK, cy=BASE // 2 - 26)
    d.rectangle([BASE - 260, BASE - 260, BASE - 92, BASE - 92], fill=SIG)
    return img


VARIANTS = {
    "click": variant_click,
    "glyph": variant_glyph,
    "switch": variant_switch,
    "plate": variant_plate,
}


def downsample(img, size):
    return img.resize((size, size), Image.LANCZOS)


def preview():
    PREVIEW.mkdir(parents=True, exist_ok=True)
    for name, fn in VARIANTS.items():
        big = fn()
        big.resize((256, 256), Image.LANCZOS).save(PREVIEW / f"{name}_256.png")
        small = downsample(big, 16)
        small.resize((160, 160), Image.NEAREST).save(PREVIEW / f"{name}_16.png")
    print("preview ->", PREVIEW)


def build(name="glyph"):
    ASSETS.mkdir(parents=True, exist_ok=True)
    img = VARIANTS[name]()
    ico = ASSETS / "dianleme.ico"
    img.save(
        ico,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (40, 40), (32, 32), (24, 24), (20, 20), (16, 16)],
    )
    img.resize((256, 256), Image.LANCZOS).save(ASSETS / "dianleme.png")
    print("icon ->", ico, ico.stat().st_size, "bytes")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        preview()
    elif len(sys.argv) > 1:
        build(sys.argv[1])
    else:
        build("click")
