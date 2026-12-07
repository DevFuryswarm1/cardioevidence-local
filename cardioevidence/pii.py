"""Mitigacion: redaccion de datos personales antes de enviar texto al modelo."""
import re

PATRONES = {
    "CURP": re.compile(r"\b[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]\d\b"),
    "CORREO": re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"),
    "TELEFONO": re.compile(r"(?<!\d)(?:\+?52[\s-]?)?\d{2,3}[\s-]?\d{3}[\s-]?\d{4}(?!\d)"),
    "NOMBRE_PACIENTE": re.compile(r"(?i)(paciente(?: de prueba)?:\s*)([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,3})"),
}


def redactar(texto: str):
    """Devuelve (texto_redactado, conteo_por_tipo)."""
    conteo = {}
    for tipo, patron in PATRONES.items():
        if tipo == "NOMBRE_PACIENTE":
            texto, n = patron.subn(lambda m: m.group(1) + "[NOMBRE]", texto)
        else:
            texto, n = patron.subn(f"[{tipo}]", texto)
        if n:
            conteo[tipo] = n
    return texto, conteo


def contiene_pii(texto: str) -> bool:
    return any(p.search(texto) for t, p in PATRONES.items() if t != "NOMBRE_PACIENTE")
