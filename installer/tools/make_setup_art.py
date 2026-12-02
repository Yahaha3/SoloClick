"""生成安装程序的 PUNCH 视觉资源（4 倍超采样后缩小，边缘不锯齿）。

    python installer/tools/make_setup_art.py

产出 (installer/assets/)
    wizard.png        164x314  左侧竖幅（欢迎页 / 完成页）
    wizard-small.png  55x55    右上角小标
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "installer" / "assets"

INK = (14, 14, 14, 255)
PAPER = (234, 232, 225, 255)
SIG = (255, 106, 19, 255)
MUTED = (120, 118, 112, 255)

SS = 4  # 超采样倍数

CN_FONTS = [
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]


def cn_font(size: int) -> ImageFont.FreeTypeFont:
    for path in CN_FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    raise SystemExit("找不到中文字体")


def draw_mark(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, ring: float, dot: float):
    """纸白圆环 + 橙色圆点：与应用图标同一枚「落点」。"""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=PAPER, width=max(1, int(ring)))
    d.ellipse([cx - dot, cy - dot, cx + dot, cy + dot], fill=SIG)


def vertical_text(img: Image.Image, text: str, x: float, y: float, size: int, gap: int, fill):
    font = cn_font(size)
    d = ImageDraw.Draw(img)
    for i, ch in enumerate(text):
        box = d.textbbox((0, 0), ch, font=font)
        w = box[2] - box[0]
        d.text((x - w / 2, y + i * gap), ch, font=font, fill=fill)


def build_wizard() -> Path:
    W, H = 164, 314
    S = SS
    img = Image.new("RGBA", (W * S, H * S), INK)
    d = ImageDraw.Draw(img)

    # 右侧信号橙竖条：呼应应用里那条「书脊」
    d.rectangle([(W - 5) * S, 0, (W - 1) * S, H * S], fill=SIG)

    draw_mark(d, (W / 2 - 2) * S, 74 * S, 40 * S, 8 * S, 17 * S)

    vertical_text(img, "点了么", (W / 2 - 2) * S, 140 * S, 30 * S, 40 * S, PAPER)

    d.text((20 * S, (H - 32) * S), "DIAN LE ME", font=cn_font(10 * S), fill=MUTED)

    img = img.resize((W, H), Image.LANCZOS)
    return _save(img, "wizard.png")


def build_small() -> Path:
    S = 55
    k = SS
    img = Image.new("RGBA", (S * k, S * k), INK)
    d = ImageDraw.Draw(img)
    draw_mark(d, S / 2 * k, S / 2 * k, 16 * k, 4 * k, 6.5 * k)
    img = img.resize((S, S), Image.LANCZOS)
    return _save(img, "wizard-small.png")


def _save(img: Image.Image, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    img.convert("RGB").save(path, optimize=True)
    print("wrote", path, img.size)
    return path


def main() -> int:
    build_wizard()
    build_small()
    return 0


if __name__ == "__main__":
    sys.exit(main())
