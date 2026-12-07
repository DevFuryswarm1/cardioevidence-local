"""Orquestacion del agente: leer lote -> redactar -> cribar -> extraer -> aprobacion -> escribir."""
import csv
import json
import os
import platform
import time

import openvino as ov
import psutil

from . import egress, pii
from .audit import Auditoria, Cronometro, sha256_texto
from .llm import CAMPOS_EXTRACCION, ESQUEMA_CRIBADO, ESQUEMA_EXTRACCION, ESQUEMA_HECHOS, ModeloLocal
from .reglas import decidir
from .policy import Politica
from .skills import Skills


def _plantilla_usuario(reg):
    return ("<registro>\n"
            f"ID: {reg['id']}\nTitulo: {reg['titulo']}\nResumen: {reg['resumen']}\n"
            "</registro>")


class Agente:
    def __init__(self, politica: Politica | None = None, verbose=True):
        self.pol = politica or Politica()
        self.verbose = verbose
        self.audit = Auditoria(self.pol.ruta_abs("dir_logs"))
        self.proc = psutil.Process()
        permitidos = self.pol["dominios_permitidos"] if self.pol["usar_pubmed"] else []
        egress.instalar(permitidos, self.audit)
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        self.audit.evento("inicio", **self.pol.resumen(), python=platform.python_version(),
                          openvino=ov.get_version())
        for clave in self.pol.rechazos:
            self.log(f"[politica] Rechazado: intento de cambiar la clave bloqueada '{clave}'")
            self.audit.evento("politica_rechazo", clave=clave)
        self.skills = Skills(self.pol["skills_validadas"], self.audit)
        self.log("[skills] Disponibles (solo frontmatter): " + ", ".join(
            f"{k} = {v.get('description', '')[:50]}..." for k, v in self.skills.catalogo.items()))
        self.modelo = None

    def log(self, msg):
        if self.verbose:
            print(msg, flush=True)

    def _herramienta(self, nombre):
        if nombre not in self.pol["herramientas_permitidas"]:
            self.audit.evento("herramienta_denegada", herramienta=nombre)
            raise PermissionError(f"Herramienta no permitida por politica: {nombre}")

    def cargar_modelo(self):
        dir_modelo = self.pol.ruta_abs("dir_modelo")
        disp = self.pol["dispositivo"]
        dispositivos = ov.Core().available_devices
        self.log(f"[runtime] OpenVINO {ov.get_version()} | dispositivos detectados: {dispositivos}")
        self.log(f"[runtime] Modo de cribado: {self.pol['modo_cribado']}")
        self.log(f"[runtime] Cargando {os.path.basename(dir_modelo)} en {disp} (OpenVINO GenAI, incrustado)...")
        self.modelo = ModeloLocal(dir_modelo, disp, self.pol["salida_estructurada"])
        rss = round(self.proc.memory_info().rss / 2**30, 2)
        self.log(f"[runtime] Modelo cargado en {self.modelo.carga_s} s | memoria del proceso: {rss} GB")
        self.audit.evento("modelo_cargado", modelo=os.path.basename(dir_modelo), dispositivo=disp,
                          dispositivos_detectados=dispositivos, carga_s=self.modelo.carga_s, rss_gb=rss)

    # ---------------- herramientas ----------------
    def leer_lote(self, ruta):
        self._herramienta("leer_lote")
        with open(ruta, encoding="utf-8") as f:
            regs = [json.loads(l) for l in f if l.strip()]
        self.audit.evento("herramienta", herramienta="leer_lote", archivo=os.path.basename(ruta), n=len(regs))
        return regs

    def redactar_datos(self, reg):
        self._herramienta("redactar_datos")
        if not self.pol["redactar_datos_personales"]:
            return reg, {}
        nuevo = dict(reg)
        conteo = {}
        for campo in ("titulo", "resumen"):
            nuevo[campo], c = pii.redactar(reg[campo])
            for k, v in c.items():
                conteo[k] = conteo.get(k, 0) + v
        if conteo:
            self.audit.evento("herramienta", herramienta="redactar_datos", id=reg["id"], redactados=conteo)
        return nuevo, conteo

    def _llamar(self, skill, reg, esquema, max_tokens):
        texto, datos, m = self.modelo.generar_json(
            self.skills.instrucciones(skill), _plantilla_usuario(reg), esquema, max_tokens)
        return texto, datos, m

    def cribar(self, reg):
        self._herramienta("cribar")
        modo = self.pol["modo_cribado"]
        if modo == "v1":  # el modelo decide directamente (version original)
            texto, datos, m = self._llamar("cribado_v1", reg, ESQUEMA_CRIBADO, self.pol["max_tokens_cribado"])
            valido = isinstance(datos, dict) and datos.get("decision") in ("incluir", "excluir")
            decision = datos["decision"] if valido else "revision_humana"
            motivo = (datos or {}).get("motivo", texto[:80])
            hechos = None
        else:  # v2: el modelo reporta hechos, el agente aplica reglas
            texto, datos, m = self._llamar("cribado", reg, ESQUEMA_HECHOS, self.pol["max_tokens_cribado"])
            valido = isinstance(datos, dict) and all(k in datos for k in ("senal", "usa_ia", "tipo"))
            hechos = datos if valido else None
            if valido:
                decision, motivo, _ = decidir(datos, reg["titulo"] + " " + reg["resumen"])
            else:
                decision, motivo = "revision_humana", "respuesta del modelo no valida"
        self.audit.evento("herramienta", herramienta="cribar", modo=modo, id=reg["id"],
                          entrada_sha=sha256_texto(_plantilla_usuario(reg)), hechos=hechos, decision=decision,
                          json_valido=valido, dispositivo=self.modelo.dispositivo, **m)
        return {"decision": decision, "motivo": motivo, "json_valido": valido, "hechos": hechos, **m}

    def extraer(self, reg):
        self._herramienta("extraer")
        texto, datos, m = self._llamar("extraccion", reg, ESQUEMA_EXTRACCION, self.pol["max_tokens_extraccion"])
        valido = isinstance(datos, dict) and all(c in datos for c in CAMPOS_EXTRACCION)
        fila = {c: str((datos or {}).get(c, "ERROR")) for c in CAMPOS_EXTRACCION}
        self.audit.evento("herramienta", herramienta="extraer", id=reg["id"], json_valido=valido,
                          dispositivo=self.modelo.dispositivo, **m)
        return fila, valido, m, texto

    def escribir_tabla(self, filas, aprobado_por):
        self._herramienta("escribir_tabla")
        dir_out = self.pol.ruta_abs("dir_salida")
        os.makedirs(dir_out, exist_ok=True)
        ruta = os.path.join(dir_out, "tabla_evidencia.csv")
        with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)
        self.audit.evento("herramienta", herramienta="escribir_tabla", archivo="out/tabla_evidencia.csv",
                          filas=len(filas), aprobado_por=aprobado_por)
        return ruta

    # ---------------- flujo principal ----------------
    def ejecutar(self, ruta_lote, auto_aprobar=False):
        if self.modelo is None:
            self.cargar_modelo()
        t0 = time.perf_counter()
        cpu_inicio = psutil.cpu_percent(None)
        regs = self.leer_lote(ruta_lote)
        self.log(f"[lote] {len(regs)} registros sinteticos leidos de {os.path.basename(ruta_lote)}\n")
        resultados, filas = [], []
        for reg in regs:
            limpio, red = self.redactar_datos(reg)
            if red:
                self.log(f"  {reg['id']}  [mitigacion] datos personales redactados: {red}")
            c = self.cribar(limpio)
            linea = f"  {reg['id']}  cribado={c['decision']:<8} {c['latencia_ms']/1000:5.1f} s  {c['tokens_por_s']:5.1f} tok/s  | {c['motivo'][:60]}"
            self.log(linea)
            r = {"id": reg["id"], "decision": c["decision"], "motivo": c["motivo"], "json_cribado": c["json_valido"],
                 "latencia_ms": c["latencia_ms"], "tokens_por_s": c["tokens_por_s"]}
            if c["decision"] == "incluir":
                fila, valido, m, crudo = self.extraer(limpio)
                r.update(json_extraccion=valido, latencia_ms=r["latencia_ms"] + m["latencia_ms"], extraccion=fila,
                         extraccion_cruda=crudo)
                filas.append({"id": reg["id"], "titulo": limpio["titulo"], **fila})
                self.log(f"           extraccion: senal={fila['senal']} | metodo={fila['metodo_ia'][:30]} | metrica={fila['metrica'][:30]}  ({m['latencia_ms']/1000:.1f} s)")
            resultados.append(r)

        total_s = round(time.perf_counter() - t0, 1)
        rss = round(self.proc.memory_info().rss / 2**30, 2)
        cpu = psutil.cpu_percent(None)
        lat = [r["latencia_ms"] for r in resultados]
        resumen = {"registros": len(regs), "incluidos": len(filas), "total_s": total_s,
                   "latencia_media_s": round(sum(lat) / len(lat) / 1000, 2), "rss_gb": rss, "cpu_pct_medio": cpu,
                   "dispositivo": self.modelo.dispositivo, "salidas_bloqueadas": egress.bloqueos()}
        self.log(f"\n[resumen] {len(filas)}/{len(regs)} incluidos | tiempo total {total_s} s | "
                 f"latencia media {resumen['latencia_media_s']} s/registro | RAM proceso {rss} GB | CPU {cpu} % | dispositivo {self.modelo.dispositivo}")
        revision = [r["id"] for r in resultados if r["decision"] == "revision_humana"]
        resumen["revision_humana"] = revision
        if revision:
            self.log(f"[revision humana] {len(revision)} registro(s) no se decidieron automaticamente: {', '.join(revision)}")
        self.audit.evento("lote_terminado", **resumen)

        ruta_tabla = None
        if filas:
            aprobado = "auto (pruebas)" if auto_aprobar else None
            if self.pol["aprobacion_humana_para_escribir"] and not auto_aprobar:
                resp = input(f"\n[aprobacion] Escribir {len(filas)} filas en out/tabla_evidencia.csv? [s/N]: ")
                aprobado = "humano" if resp.strip().lower() in ("s", "si", "y") else None
            self.audit.evento("aprobacion", resultado=aprobado or "rechazada")
            if aprobado:
                ruta_tabla = self.escribir_tabla(filas, aprobado)
                self.log(f"[salida] Tabla de evidencia escrita: {ruta_tabla}")
            else:
                self.log("[salida] Escritura cancelada por el revisor humano. No se escribio ningun archivo.")
        resumen["tabla"] = ruta_tabla
        return resultados, resumen
