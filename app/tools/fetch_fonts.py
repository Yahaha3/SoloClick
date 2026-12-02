"""
重新子集化界面字体（离线可用）。

界面文案改动后，中文字符集会变，需要重跑本脚本，否则新字会回退到系统字体。

用法： python tools/fetch_fonts.py
"""

import pathlib
import re
import time
import urllib.parse
import urllib.request

APP = pathlib.Path(__file__).resolve().parent.parent
FONT_DIR = APP / "fonts"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def get(url: str) -> bytes:
    for _ in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return urllib.request.urlopen(req, timeout=40).read()
        except Exception:
            time.sleep(1.2)
    raise SystemExit(f"下载失败：{url[:70]}")


def main() -> None:
    src = "".join(
        (APP / f).read_text(encoding="utf-8") for f in ("index.html", "app.js", "punch.css")
    )
    cjk = set(re.findall(r"[^\x00-\x7F]", src)) | set("，。：；、（）「」『』…—－％/")
    latin = "".join(sorted({c for c in src if 32 <= ord(c) < 127}))
    text = "".join(sorted(cjk))
    print(f"中文/全角字符 {len(text)} 个，拉丁字符 {len(latin)} 个")

    FONT_DIR.mkdir(exist_ok=True)
    jobs = [
        ("Noto+Sans+SC:wght@900", "notosc-900.woff2", text),
        ("Noto+Sans+SC:wght@400", "notosc-400.woff2", text),
        ("Archivo+Black", "archivo-black.woff2", latin),
        ("Archivo:wght@400", "archivo-400.woff2", latin),
        ("Archivo:wght@600", "archivo-600.woff2", latin),
    ]
    for family, out, charset in jobs:
        css = get(
            f"https://fonts.googleapis.com/css2?family={family}"
            f"&display=block&text={urllib.parse.quote(charset)}"
        ).decode("utf-8")
        urls = re.findall(r"url\((https://[^)]+)\)", css)
        if not urls:
            print(f"  ! {family} 没有返回字体地址")
            continue
        data = get(urls[0])
        (FONT_DIR / out).write_bytes(data)
        print(f"  {out:22s} {len(data):>7d} bytes")


if __name__ == "__main__":
    main()
