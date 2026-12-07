"""Politica como configuracion: seccion bloqueada vs. ajustable (policy.toml)."""
import hashlib
import os
import tomllib

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _convertir(valor: str, ejemplo):
    if isinstance(ejemplo, bool):
        return valor.strip().lower() in ("1", "true", "si", "yes")
    if isinstance(ejemplo, int):
        return int(valor)
    return valor


def leer_env(ruta_env: str) -> dict:
    """Lee un archivo .env simple (CLAVE=valor) sin dependencias externas."""
    datos = {}
    if os.path.exists(ruta_env):
        with open(ruta_env, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea and not linea.startswith("#") and "=" in linea:
                    k, v = linea.split("=", 1)
                    datos[k.strip()] = v.strip()
    return datos


class Politica:
    def __init__(self, ruta: str | None = None, entorno: dict | None = None):
        self.ruta = ruta or os.path.join(RAIZ, "policy.toml")
        with open(self.ruta, "rb") as f:
            crudo = f.read()
        self.hash = hashlib.sha256(crudo).hexdigest()
        datos = tomllib.loads(crudo.decode("utf-8"))
        self.bloqueada = dict(datos["bloqueada"])
        self.ajustable = dict(datos["ajustable"])
        self.rechazos = []  # intentos de cambiar claves bloqueadas

        if entorno is None:
            entorno = {**leer_env(os.path.join(RAIZ, ".env")), **os.environ}
        for clave, valor in entorno.items():
            if not clave.startswith("CE_"):
                continue
            nombre = clave[3:].lower()
            if nombre in self.ajustable:
                self.ajustable[nombre] = _convertir(valor, self.ajustable[nombre])
            elif nombre in self.bloqueada:
                self.rechazos.append(nombre)

        if self.bloqueada["host_servidor"] not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("Politica invalida: host_servidor debe ser loopback (127.0.0.1)")
        if self.ajustable["dispositivo"] not in self.bloqueada["dispositivos_permitidos"]:
            raise ValueError(f"Dispositivo no permitido: {self.ajustable['dispositivo']}")

    def __getitem__(self, clave):
        if clave in self.bloqueada:
            return self.bloqueada[clave]
        return self.ajustable[clave]

    def ruta_abs(self, clave):
        valor = self[clave]
        return valor if os.path.isabs(valor) else os.path.join(RAIZ, valor)

    def resumen(self):
        return {"hash_politica": self.hash[:16], "bloqueada": self.bloqueada,
                "ajustable": self.ajustable, "rechazos": self.rechazos}
