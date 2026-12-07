"""Empaqueta el agente en un zip (sin modelos, .env, logs ni salidas) y genera SHA256SUMS.txt.

  python scripts/empaquetar.py
"""
import hashlib
import os
import sys
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from cardioevidence import __version__  # noqa: E402

EXCLUIR_DIRS = {".venv", "models", "logs", "out", "dist", "__pycache__", ".git"}
EXCLUIR_ARCH = {".env"}


def main():
    os.chdir(RAIZ)
    os.makedirs("dist", exist_ok=True)
    nombre = f"cardioevidence-local-{__version__}.zip"
    ruta = os.path.join("dist", nombre)
    n = 0
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, archivos in os.walk("."):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUIR_DIRS)
            for a in sorted(archivos):
                if a in EXCLUIR_ARCH or a.endswith(".pyc") or (base.endswith("data") and a.startswith("pubmed_")):
                    continue
                p = os.path.join(base, a)
                z.write(p, os.path.join("cardioevidence-local", os.path.relpath(p, ".")))
                n += 1
    h = hashlib.sha256(open(ruta, "rb").read()).hexdigest()
    with open(os.path.join("dist", "SHA256SUMS.txt"), "w", encoding="utf-8") as f:
        f.write(f"{h}  {nombre}\n")
    print(f"Paquete: {ruta} ({n} archivos, {os.path.getsize(ruta)/1024:.0f} KB)")
    print(f"SHA-256: {h}")
    print("Hash guardado en dist/SHA256SUMS.txt")


if __name__ == "__main__":
    main()
