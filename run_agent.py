"""CardioEvidence Local - punto de entrada.

  python run_agent.py                         # procesa data/lote_sintetico.jsonl
  python run_agent.py --lote otro.jsonl
  python run_agent.py --servir                # API local en 127.0.0.1:8765
  python run_agent.py --pubmed "heart sound deep learning"   # requiere usar_pubmed=true
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cardioevidence.agent import Agente  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Agente local de cribado y extraccion (OpenVINO GenAI)")
    ap.add_argument("--lote", default=os.path.join("data", "lote_sintetico.jsonl"))
    ap.add_argument("--servir", action="store_true", help="Inicia la API local en 127.0.0.1")
    ap.add_argument("--pubmed", metavar="CONSULTA", help="Busca titulos en PubMed (componente en red, opcional)")
    ap.add_argument("--auto-aprobar", action="store_true", help="Solo para pruebas: omite la pregunta de aprobacion")
    args = ap.parse_args()

    print("=" * 78)
    print(" CardioEvidence Local  |  inferencia local con OpenVINO GenAI  |  datos sinteticos")
    print("=" * 78)
    agente = Agente()
    if args.pubmed:
        from cardioevidence.pubmed import buscar_pubmed
        try:
            args.lote = buscar_pubmed(agente, args.pubmed)
            print(f"[pubmed] Registros guardados en {args.lote}")
        except Exception as e:  # sin red o bloqueado por la guardia de salida
            print(f"[pubmed] No disponible ({type(e).__name__}: {e}). Continuo con el lote local.")
    if args.servir:
        from cardioevidence.server import servir
        servir(agente)
        return
    agente.ejecutar(args.lote, auto_aprobar=args.auto_aprobar)
    print(f"[auditoria] Log estructurado: {agente.audit.ruta}")


if __name__ == "__main__":
    main()
