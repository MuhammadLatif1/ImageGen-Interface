# PyInstaller: run from the repository root with `pyinstaller packaging/LocalImageGen.spec`
from pathlib import Path

root = Path(SPECPATH).parent
a = Analysis(
    [str(root / "backend" / "desktop.py")],
    pathex=[str(root / "backend")],
    datas=[
        (str(root / "frontend"), "frontend"),
        (str(root / "workflows" / "templates"), "workflows/templates"),
        (str(root / "config.json"), "."),
    ],
    hiddenimports=["comfy_engine", "webview.platforms.winforms", "webview.platforms.edgechromium"],
    excludes=["tkinter", "pytest", "numpy"],
)
exe = EXE(
    PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="LocalImageGen", console=False, upx=False,
    icon=str(root / "build" / "icon.ico"),
)
COLLECT(exe, a.binaries, a.datas, upx=False, name="LocalImageGen")
