"""Cribado V2: el modelo reporta hechos y el agente decide con reglas explicitas.
La senal que reporta el modelo debe estar respaldada por palabras del texto
(evita que el modelo 'vea' PCG en un estudio de resonancia, como paso en V1)."""
import unicodedata

PALABRAS = {
    "PCG": ["fonocardiogram", "pcg", "sonidos cardiacos", "sonido cardiaco", "soplo", "s1", "s2",
            "estetoscopio", "auscultacion cardiaca", "ruidos cardiacos"],
    "ECG": ["ecg", "electrocardiogram", "derivacion", "arritmia", "fibrilacion", "holter"],
}


def _normalizar(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def senal_respaldada(senal, texto):
    t = _normalizar(texto)
    partes = senal.split("+") if senal in ("PCG", "ECG", "PCG+ECG") else []
    return bool(partes) and all(any(p in t for p in PALABRAS[s]) for s in partes)


def decidir(hechos, texto):
    """Devuelve (decision, motivo, respaldada)."""
    senal = hechos.get("senal", "ninguna")
    respaldada = senal_respaldada(senal, texto)
    if hechos.get("tipo") == "editorial":
        return "excluir", "editorial u opinion sin datos", respaldada
    if senal in ("otra", "ninguna"):
        return "excluir", f"senal no cardiaca ({senal})", respaldada
    if not respaldada:
        return "excluir", f"el modelo reporto {senal} pero el texto no lo respalda", respaldada
    metodo = str(hechos.get("metodo_ia", "")).strip().lower()
    sin_metodo = metodo in ("", "ninguno", "no reportado", "n/a")
    if (hechos.get("usa_ia") == "si") == sin_metodo:
        # El modelo se contradice (p. ej. usa_ia="no" pero nombra un modelo): no decide el agente
        return "revision_humana", f"contradiccion: usa_ia={hechos.get('usa_ia')} y metodo='{metodo[:25]}'", respaldada
    if hechos.get("usa_ia") != "si":
        return "excluir", f"{senal} sin metodo de IA", respaldada
    return "incluir", f"{senal} + IA ({hechos.get('metodo_ia', '')[:30]})", respaldada
