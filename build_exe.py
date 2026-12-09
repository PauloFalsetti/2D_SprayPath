"""
Gera o executável do 2D SprayPath para o sistema operacional em que este script é executado.

    python build_exe.py              # executável (dist/SprayPath.exe, dist/SprayPath ou dist/SprayPath.app)
    python build_exe.py --test       # idem e, em seguida, roda `SprayPath --selftest` no executável gerado

O PyInstaller não compila para outro sistema: rode no Windows para obter o .exe, no Linux para o binário
Linux e no macOS para o .app (ou use o workflow do GitHub Actions em .github/workflows/build.yml,
que faz os três, testa cada executável e publica os arquivos com checksums).
"""
import os
import subprocess
import sys


def exe_path():
    if sys.platform == "win32":
        return os.path.join("dist", "SprayPath.exe")
    if sys.platform == "darwin":
        return os.path.join("dist", "SprayPath.app", "Contents", "MacOS", "SprayPath")
    return os.path.join("dist", "SprayPath")


def main(argv):
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller não encontrado. Instale com:  pip install -r requirements-build.txt")
        return 1
    if not os.path.exists(os.path.join("assets", "icon.png")):
        subprocess.call([sys.executable, os.path.join("tools", "make_icon.py")])
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "SprayPath.spec"]
    print(" ".join(cmd))
    rc = subprocess.call(cmd)
    if rc != 0:
        return rc
    print("\nPronto: veja a pasta dist/")
    if "--test" in argv:
        log = os.path.join("dist", "selftest.log")
        rc = subprocess.call([exe_path(), "--selftest", "--selftest-out", log])
        print(open(log).read() if os.path.exists(log) else "(sem log)")
        print("Teste do executável:", "OK" if rc == 0 else f"FALHOU (código {rc})")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
