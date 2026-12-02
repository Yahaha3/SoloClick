# -*- mode: python ; coding: utf-8 -*-
# 点了么 · PUNCH 打包配置
#   python -m PyInstaller DianLeMe.spec --noconfirm --clean

from pathlib import Path

ROOT = Path(SPECPATH).resolve()

a = Analysis(
    [str(ROOT / 'app' / 'desktop.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / 'app' / 'index.html'), 'app'),
        (str(ROOT / 'app' / 'punch.css'), 'app'),
        (str(ROOT / 'app' / 'app.js'), 'app'),
        (str(ROOT / 'app' / 'fonts'), 'app/fonts'),
        (str(ROOT / 'app' / 'assets' / 'dianleme.ico'), 'app/assets'),
    ],
    hiddenimports=['core'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'PIL', 'numpy', 'unittest'],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='点了么',
    icon=str(ROOT / 'app' / 'assets' / 'dianleme.ico'),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
