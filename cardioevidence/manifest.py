"""Verificacion de integridad del modelo contra MODEL_MANIFEST.json."""
import hashlib
import json
import os


def _sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def verificar_modelo(dir_modelo):
    ruta = os.path.join(dir_modelo, "MODEL_MANIFEST.json")
    if not os.path.exists(ruta):
        return False, "falta MODEL_MANIFEST.json (corre scripts/manifest_modelo.py)"
    esperado = json.load(open(ruta, encoding="utf-8"))["sha256"]
    malos = [f for f, h in esperado.items() if _sha256(os.path.join(dir_modelo, f)) != h]
    return (not malos), (f"{len(esperado)} archivos coinciden" if not malos else f"no coinciden: {malos}")
