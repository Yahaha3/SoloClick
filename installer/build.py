"""打包安装程序。

    python installer/build.py            # 正常打包（需要管理员权限运行安装器）
    python installer/build.py --preview  # 不打驱动、免提权的预览版，仅用于界面验收

做的事情：
  1. 把 dist/点了么.exe 复制到 installer/payload/
  2. 缺少驱动安装包时，从 vendor/Interception.zip 里解出来
  3. 找到 ISCC.exe 并编译 installer/setup.iss
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import winreg
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "installer"
PAYLOAD = INSTALLER / "payload"
SPEC = INSTALLER / "setup.iss"
APP_EXE = ROOT / "dist" / "点了么.exe"
DRIVER_ZIP = ROOT / "vendor" / "Interception.zip"

ISCC_CANDIDATES = [
    r"D:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
]


def find_iscc() -> str:
    for root, sub in (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ):
        try:
            key = winreg.OpenKey(root, sub)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(key)[0]):
            try:
                name = winreg.EnumKey(key, i)
                sk = winreg.OpenKey(key, name)
                if "Inno" not in str(winreg.QueryValueEx(sk, "DisplayName")[0]):
                    continue
                loc = Path(winreg.QueryValueEx(sk, "InstallLocation")[0]) / "ISCC.exe"
                if loc.exists():
                    return str(loc)
            except OSError:
                continue
    for cand in ISCC_CANDIDATES:
        if Path(cand).exists():
            return cand
    found = shutil.which("ISCC")
    if found:
        return found
    raise SystemExit("找不到 ISCC.exe，请先安装 Inno Setup 6：winget install JRSoftware.InnoSetup --source winget")


def sync_payload() -> None:
    PAYLOAD.mkdir(parents=True, exist_ok=True)
    if not APP_EXE.exists():
        raise SystemExit(f"缺少 {APP_EXE}，先跑 PyInstaller 打包主程序")
    target = PAYLOAD / APP_EXE.name
    if not target.exists() or target.stat().st_mtime < APP_EXE.stat().st_mtime:
        shutil.copy2(APP_EXE, target)
        print(f"payload <- {APP_EXE.name} ({APP_EXE.stat().st_size:,} B)")

    readme = INSTALLER / "使用说明.txt"
    if readme.exists():
        shutil.copy2(readme, PAYLOAD / readme.name)

    need = [
        PAYLOAD / "driver" / "install-interception.exe",
        PAYLOAD / "interception.dll",
        PAYLOAD / "license" / "LGPL-3.0.txt",
    ]
    if any(not p.exists() for p in need):
        if not DRIVER_ZIP.exists():
            raise SystemExit("缺少驱动文件，且没有 vendor/Interception.zip")
        pairs = {
            "Interception/command line installer/install-interception.exe": PAYLOAD / "driver" / "install-interception.exe",
            "Interception/library/x64/interception.dll": PAYLOAD / "interception.dll",
            "Interception/licenses/non-commercial-usage/LGPL 3.0.txt": PAYLOAD / "license" / "LGPL-3.0.txt",
            "Interception/licenses/commercial-usage/Interception.pdf": PAYLOAD / "license" / "Interception-商业授权说明.pdf",
        }
        with zipfile.ZipFile(DRIVER_ZIP) as z:
            for member, dest in pairs.items():
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(member) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
                print(f"payload <- {dest.name} ({dest.stat().st_size:,} B)")


def main() -> int:
    preview = "--preview" in sys.argv
    sync_payload()
    iscc = find_iscc()
    args = [iscc]
    if preview:
        args.append("-DPREVIEW")
    args.append(str(SPEC))
    print("run:", " ".join(args))
    rc = subprocess.call(args, cwd=str(INSTALLER))
    if rc != 0:
        return rc
    out = ROOT / "dist" / ("preview-安装程序.exe" if preview else "点了么-1.0.0-安装程序.exe")
    if out.exists():
        print(f"done: {out} ({out.stat().st_size / 1048576:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
