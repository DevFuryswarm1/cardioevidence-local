"""Log de auditoria estructurado (JSON Lines). Nunca guarda el texto de los registros,
solo su hash SHA-256, para no copiar datos protegidos a los logs."""
import hashlib
import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone

_lock = threading.Lock()


def sha256_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


class Auditoria:
    def __init__(self, dir_logs: str):
        os.makedirs(dir_logs, exist_ok=True)
        self.sesion = uuid.uuid4().hex[:8]
        self.ruta = os.path.join(dir_logs, "audit.jsonl")

    def evento(self, tipo: str, **datos):
        registro = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "sesion": self.sesion,
            "evento": tipo,
            **datos,
        }
        with _lock, open(self.ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        return registro


class Cronometro:
    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.ms = round((time.perf_counter() - self.t0) * 1000, 1)
