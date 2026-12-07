"""Modo servidor opcional: expone el cribado por HTTP solo en 127.0.0.1 (politica bloqueada)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_lock = threading.Lock()


def servir(agente):
    host, puerto = agente.pol["host_servidor"], agente.pol["puerto_servidor"]
    if agente.modelo is None:
        agente.cargar_modelo()

    class Manejador(BaseHTTPRequestHandler):
        def _responder(self, codigo, datos):
            cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self):
            if self.path == "/salud":
                self._responder(200, {"estado": "ok", "dispositivo": agente.modelo.dispositivo})
            else:
                self._responder(404, {"error": "no encontrado"})

        def do_POST(self):
            if self.path != "/cribar":
                return self._responder(404, {"error": "no encontrado"})
            if self.headers.get("Origin"):  # bloquea solicitudes de origen cruzado (navegador)
                agente.audit.evento("solicitud_rechazada", motivo="origen_cruzado")
                return self._responder(403, {"error": "origen cruzado no permitido"})
            largo = int(self.headers.get("Content-Length", 0))
            reg = json.loads(self.rfile.read(largo) or b"{}")
            reg.setdefault("id", "API")
            with _lock:
                limpio, _ = agente.redactar_datos({"id": reg["id"], "titulo": reg.get("titulo", ""),
                                                   "resumen": reg.get("resumen", "")})
                self._responder(200, agente.cribar(limpio))

        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer((host, puerto), Manejador)
    agente.audit.evento("servidor_iniciado", host=host, puerto=puerto)
    print(f"[servidor] Escuchando en http://{host}:{puerto}  (GET /salud, POST /cribar). Ctrl+C para detener.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
