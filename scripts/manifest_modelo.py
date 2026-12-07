"""Inventario del modelo convertido: tamano antes/despues, precision y hashes SHA-256.

  python scripts/manifest_modelo.py models/qwen2.5-1.5b-instruct-int4-ov --original Qwen/Qwen2.5-1.5B-Instruct
"""
import argparse
import glob
import hashlib
import json
import os

import openvino as ov


def tam_dir(ruta, patron="*"):
    return sum(os.path.getsize(p) for p in glob.glob(os.path.join(ruta, "**", patron), recursive=True) if os.path.isfile(p))


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def tam_original(repo):
    """Busca los pesos originales (safetensors) en la cache de Hugging Face."""
    cache = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME", os.path.join(os.path.expanduser("~"), ".cache", "huggingface")), "hub")
    carpeta = os.path.join(cache, "models--" + repo.replace("/", "--"))
    if not os.path.isdir(carpeta):
        return None
    # En Windows sin symlinks los archivos quedan en snapshots/; con symlinks, en blobs/.
    # Se omiten los enlaces para no contar dos veces el mismo archivo.
    total = 0
    for p in glob.glob(os.path.join(carpeta, "**", "*"), recursive=True):
        if os.path.isfile(p) and not os.path.islink(p) and os.path.getsize(p) > 50 * 2**20:
            total += os.path.getsize(p)
    return total or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir_modelo")
    ap.add_argument("--original", help="repo de Hugging Face del modelo original")
    a = ap.parse_args()
    modelo = ov.Core().read_model(os.path.join(a.dir_modelo, "openvino_model.xml"))
    def info(*claves):
        try:
            return modelo.get_rt_info(["nncf", "weight_compression", *claves]).astype(str)
        except Exception:
            return "no disponible"
    archivos = sorted(p for p in os.listdir(a.dir_modelo) if p.endswith((".xml", ".bin")))
    m = {
        "modelo_original": a.original,
        "tamano_original_gb": round(tam_original(a.original) / 2**30, 2) if a.original and tam_original(a.original) else None,
        "tamano_ir_gb": round(tam_dir(a.dir_modelo, "*.bin") / 2**30, 2),
        "compresion": {"modo": info("mode"), "group_size": info("group_size"), "ratio": info("ratio"),
                       "respaldo": info("backup_mode")},
        "sha256": {f: sha256(os.path.join(a.dir_modelo, f)) for f in archivos},
    }
    with open(os.path.join(a.dir_modelo, "MODEL_MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2)
    print(json.dumps({k: v for k, v in m.items() if k != "sha256"}, indent=2, ensure_ascii=False))
    print(f"Hashes de {len(archivos)} archivos guardados en {a.dir_modelo}/MODEL_MANIFEST.json")


if __name__ == "__main__":
    main()
