# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: pyinstaller SprayPath.spec   (ou: python build_exe.py)
# Windows/Linux: um único executável. macOS: SprayPath.app. Não exige Python nem bibliotecas no destino.
import sys

block_cipher = None

# módulos pesados que o programa não usa (reduz o tamanho)
EXCLUDES = [
    "PyQt5", "PyQt6", "PySide2", "PySide6", "wx", "gi", "IPython", "jupyter", "notebook", "pytest", "pandas",
    "sphinx", "docutils", "matplotlib.backends.backend_qt5agg", "matplotlib.backends.backend_qt",
    "matplotlib.backends.backend_gtk3agg", "matplotlib.backends.backend_wxagg",
    "matplotlib.backends.backend_webagg", "matplotlib.tests", "numpy.tests", "scipy.tests",
]
HIDDEN = ["matplotlib.backends.backend_tkagg", "scipy.signal", "scipy.optimize", "scipy.interpolate",
          "PIL._tkinter_finder", "PIL.ImageTk"]

a = Analysis(
    ["SprayCoating_15.py"],
    pathex=["."],
    binaries=[],
    datas=[("assets/icon.png", "assets")],
    hiddenimports=HIDDEN,
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUDES,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

win = sys.platform == "win32"
mac = sys.platform == "darwin"

if mac:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SprayPath", debug=False, strip=False, upx=False,
              console=False, disable_windowed_traceback=False)
    coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=False, name="SprayPath")
    app = BUNDLE(coll, name="SprayPath.app", icon="assets/icon.png", bundle_identifier="br.edu.ifsp.spraypath",
                 info_plist={"CFBundleShortVersionString": "15.0", "NSHighResolutionCapable": True})
else:
    exe = EXE(
        pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [],
        name="SprayPath",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        runtime_tmpdir=None,
        console=False,          # aplicativo gráfico, sem janela de terminal
        disable_windowed_traceback=False,
        icon="assets/icon.ico" if win else None,
        version="packaging/version_info.txt" if win else None,
    )
