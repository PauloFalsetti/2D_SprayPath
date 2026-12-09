"""
Gera o pacote Debian/Ubuntu (.deb) do 2D SprayPath a partir do binário dist/SprayPath.

    python build_exe.py            # gera dist/SprayPath (no Linux)
    python tools/build_deb.py      # gera dist/spraypath_<versão>_<arquitetura>.deb

Instalação:  sudo apt install ./dist/spraypath_15.0_amd64.deb      Remoção: sudo apt remove spraypath
O binário (PyInstaller) já inclui Python, Tk, NumPy, SciPy e Matplotlib: não há outras dependências.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from spraypath import __version__  # noqa: E402

DESKTOP = """[Desktop Entry]
Type=Application
Name=2D SprayPath
Name[pt_BR]=2D SprayPath
Comment=Spray coating path planner and G-code generator
Comment[pt_BR]=Planejador de percurso de spray e gerador de G-code
Exec=/usr/bin/spraypath
Icon=spraypath
Terminal=false
Categories=Science;Engineering;Education;
StartupWMClass=SprayPath
"""

CONTROL = """Package: spraypath
Version: {version}
Section: science
Priority: optional
Architecture: {arch}
Depends: libc6, libx11-6
Maintainer: 2D SprayPath <noreply@users.noreply.github.com>
Homepage: https://github.com/PauloFalsetti/2D_SprayPath
Description: Spray coating path planner and G-code generator
 2D SprayPath plans zigzag, spiral and concentric spray paths over rectangular,
 circular, elliptical and polygonal substrates, simulates the deposited dose and
 generates G-code. Self-contained build: Python and all libraries are bundled.
"""


def main():
    binary = os.path.join(ROOT, "dist", "SprayPath")
    if not os.path.isfile(binary):
        print("dist/SprayPath não encontrado. Rode antes:  python build_exe.py")
        return 1
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    pkg = f"spraypath_{__version__}_{arch}"
    stage = tempfile.mkdtemp(prefix="spraypath-deb-")
    try:
        top = os.path.join(stage, pkg)

        def put(src, dst, mode):
            dst = os.path.join(top, dst)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            os.chmod(dst, mode)

        put(binary, "usr/lib/spraypath/SprayPath", 0o755)
        os.makedirs(os.path.join(top, "usr/bin"), exist_ok=True)
        os.symlink("../lib/spraypath/SprayPath", os.path.join(top, "usr/bin/spraypath"))
        put(os.path.join(ROOT, "assets", "icon.png"), "usr/share/icons/hicolor/256x256/apps/spraypath.png", 0o644)
        for name in ("README.md", "LICENSE"):
            put(os.path.join(ROOT, name), f"usr/share/doc/spraypath/{name}", 0o644)
        shutil.copytree(os.path.join(ROOT, "docs"), os.path.join(top, "usr/share/doc/spraypath/docs"))
        shutil.copytree(os.path.join(ROOT, "examples"), os.path.join(top, "usr/share/doc/spraypath/examples"))
        os.makedirs(os.path.join(top, "usr/share/applications"), exist_ok=True)
        with open(os.path.join(top, "usr/share/applications/spraypath.desktop"), "w") as f:
            f.write(DESKTOP)
        os.chmod(os.path.join(top, "usr/share/applications/spraypath.desktop"), 0o644)
        os.makedirs(os.path.join(top, "DEBIAN"), exist_ok=True)
        with open(os.path.join(top, "DEBIAN/control"), "w") as f:
            f.write(CONTROL.format(version=__version__, arch=arch))
        for d, _, _ in os.walk(top):
            os.chmod(d, 0o755)
        out = os.path.join(ROOT, "dist", pkg + ".deb")
        subprocess.check_call(["dpkg-deb", "--root-owner-group", "--build", "-Zxz", top, out])
        print("Pacote:", out)
        return 0
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
