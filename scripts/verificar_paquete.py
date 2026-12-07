"""Verifica el hash SHA-256 de un paquete contra SHA256SUMS.txt antes de instalarlo.

  python verificar_paquete.py cardioevidence-local-1.0.0.zip SHA256SUMS.txt
"""
import hashlib
import sys


def main():
    paquete, sumas = sys.argv[1], sys.argv[2]
    real = hashlib.sha256(open(paquete, "rb").read()).hexdigest()
    esperado = {l.split()[1]: l.split()[0] for l in open(sumas, encoding="utf-8") if l.strip()}
    nombre = paquete.replace("\\", "/").split("/")[-1]
    ok = esperado.get(nombre) == real
    print(f"Esperado: {esperado.get(nombre)}\nCalculado: {real}\nResultado: {'VERIFICADO' if ok else 'NO COINCIDE - NO INSTALAR'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
