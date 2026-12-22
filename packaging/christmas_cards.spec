# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
ICON_DIR = ROOT / "packaging" / "icons"
APP_NAME = "Christmas Cards"

datas = [
    (str(ROOT / "christmas_cards" / "templates"), "christmas_cards/templates"),
    (str(ROOT / "christmas_cards" / "static"), "christmas_cards/static"),
    (str(ROOT / "alembic"), "alembic"),
    (str(ROOT / "alembic.ini"), "."),
]
datas += collect_data_files("alembic")
datas += collect_data_files("reportlab")

hiddenimports = [
    "christmas_cards",
    "christmas_cards.desktop",
    "christmas_cards.web",
    "christmas_cards.cli",
    "christmas_cards.database",
    "christmas_cards.book",
    "christmas_cards.models",
    "christmas_cards.backup",
    "christmas_cards.labels",
    "sqlalchemy.dialects.sqlite",
    "alembic.runtime.migration",
    "logging.config",
    "logging.handlers",
    "webview",
]
hiddenimports += collect_submodules("webview")

icon = None
if sys.platform == "darwin" and (ICON_DIR / "christmas-cards.icns").is_file():
    icon = str(ICON_DIR / "christmas-cards.icns")
elif sys.platform == "win32" and (ICON_DIR / "christmas-cards.ico").is_file():
    icon = str(ICON_DIR / "christmas-cards.ico")
elif (ICON_DIR / "christmas-cards.png").is_file():
    icon = str(ICON_DIR / "christmas-cards.png")

a = Analysis(
    [str(ROOT / "christmas_cards" / "desktop.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=sys.platform == "darwin",
    icon=icon,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=icon,
        bundle_identifier="com.sparkrocketlab.christmascards",
        info_plist={
            "CFBundleDisplayName": APP_NAME,
            "CFBundleName": APP_NAME,
            "CFBundleShortVersionString": "0.2.0",
            "CFBundleVersion": "0.2.0",
            "LSMinimumSystemVersion": "11.0",
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,
        },
    )
