"""Herramienta opcional (unico componente en red): busca titulos en PubMed E-utilities.
Solo funciona si usar_pubmed = true; el dominio esta en la lista permitida bloqueada."""
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime

from .audit import sha256_texto

URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def buscar_pubmed(agente, consulta, maximo=5):
    agente._herramienta("buscar_pubmed")
    q = urllib.parse.urlencode({"db": "pubmed", "term": consulta, "retmax": maximo, "retmode": "json"})
    with urllib.request.urlopen(URL + "esearch.fcgi?" + q, timeout=agente.pol["tiempo_limite_segundos"]) as r:
        ids = json.load(r)["esearchresult"]["idlist"]
    q = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(ids), "retmode": "json"})
    with urllib.request.urlopen(URL + "esummary.fcgi?" + q, timeout=agente.pol["tiempo_limite_segundos"]) as r:
        res = json.load(r)["result"]
    regs = [{"id": f"PMID-{i}", "titulo": res[i]["title"], "resumen": res[i]["title"], "anio": res[i].get("pubdate", "")[:4]}
            for i in ids]
    ruta = os.path.join("data", f"pubmed_{datetime.now():%Y%m%d_%H%M%S}.jsonl")
    with open(ruta, "w", encoding="utf-8") as f:
        for reg in regs:
            f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    agente.audit.evento("herramienta", herramienta="buscar_pubmed", consulta_sha=sha256_texto(consulta), n=len(regs), archivo=ruta)
    return ruta
