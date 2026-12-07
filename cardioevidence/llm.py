"""Modelo local incrustado con OpenVINO GenAI (sin servidor de modelos)."""
import json
import os
import time

import openvino_genai as ov_genai

ESQUEMA_CRIBADO = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["incluir", "excluir"]},
        "motivo": {"type": "string", "maxLength": 160},
    },
    "required": ["decision", "motivo"],
}
ESQUEMA_HECHOS = {
    "type": "object",
    "properties": {
        "senal": {"type": "string", "enum": ["PCG", "ECG", "PCG+ECG", "otra", "ninguna"]},
        "usa_ia": {"type": "string", "enum": ["si", "no"]},
        "tipo": {"type": "string", "enum": ["estudio", "editorial"]},
        "metodo_ia": {"type": "string", "maxLength": 60},
    },
    "required": ["senal", "usa_ia", "tipo", "metodo_ia"],
}
CAMPOS_EXTRACCION = ["senal", "tarea", "metodo_ia", "n_muestra", "metrica", "hardware"]
ESQUEMA_EXTRACCION = {
    "type": "object",
    "properties": {c: {"type": "string", "maxLength": 120} for c in CAMPOS_EXTRACCION},
    "required": CAMPOS_EXTRACCION,
}


class ModeloLocal:
    def __init__(self, dir_modelo: str, dispositivo: str, salida_estructurada: bool):
        if not os.path.exists(os.path.join(dir_modelo, "openvino_model.xml")):
            raise FileNotFoundError(
                f"No encuentro el modelo en {dir_modelo}. Sigue el paso 'Descargar y convertir el modelo' del README.")
        t0 = time.perf_counter()
        self.pipe = ov_genai.LLMPipeline(dir_modelo, dispositivo)
        self.carga_s = round(time.perf_counter() - t0, 2)
        self.dispositivo = dispositivo
        self.dir_modelo = dir_modelo
        self.salida_estructurada = salida_estructurada

    def generar_json(self, sistema: str, usuario: str, esquema: dict, max_tokens: int):
        historia = ov_genai.ChatHistory()
        historia.append({"role": "system", "content": sistema})
        historia.append({"role": "user", "content": usuario})
        cfg = ov_genai.GenerationConfig()
        cfg.max_new_tokens = max_tokens
        cfg.do_sample = False  # greedy: reproducible
        if self.salida_estructurada:
            cfg.structured_output_config = ov_genai.StructuredOutputConfig(json_schema=json.dumps(esquema))
        res = self.pipe.generate(historia, cfg)
        texto = res.texts[0]
        pm = res.perf_metrics
        metricas = {
            "tokens_entrada": int(pm.get_num_input_tokens()),
            "tokens_salida": int(pm.get_num_generated_tokens()),
            "ttft_ms": round(pm.get_ttft().mean, 1),
            "tokens_por_s": round(pm.get_throughput().mean, 1),
            "latencia_ms": round(pm.get_generate_duration().mean, 1),
        }
        return texto, interpretar_json(texto), metricas


def interpretar_json(texto: str):
    """Intenta leer el JSON de la respuesta; devuelve None si no es valido."""
    t = texto.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("json"):
            t = t[4:]
    ini, fin = t.find("{"), t.rfind("}")
    if ini == -1 or fin == -1:
        return None
    try:
        return json.loads(t[ini:fin + 1])
    except json.JSONDecodeError:
        return None
