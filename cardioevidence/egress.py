"""Guardia de salida: bloquea cualquier conexion de red que no vaya a loopback
o a un dominio de la lista permitida. Se instala antes de cargar el modelo."""
import ipaddress
import os
import socket
import urllib.request

_original_connect = socket.socket.connect
_original_getaddrinfo = socket.getaddrinfo
_estado = {"permitidos": set(), "auditoria": None, "bloqueos": 0}


class SalidaBloqueada(ConnectionRefusedError):
    pass


def _es_loopback(host) -> bool:
    if host in ("localhost",):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _registrar(host, puerto):
    _estado["bloqueos"] += 1
    if _estado["auditoria"]:
        _estado["auditoria"].evento("salida_bloqueada", host=str(host), puerto=puerto)


def _getaddrinfo(host, port, *args, **kwargs):
    nombre = host.decode() if isinstance(host, bytes) else host
    if nombre is None or _es_loopback(nombre):
        return _original_getaddrinfo(host, port, *args, **kwargs)
    if nombre in _estado["permitidos"]:
        res = _original_getaddrinfo(host, port, *args, **kwargs)
        _estado["ips_permitidas"].update(info[4][0] for info in res)
        return res
    _registrar(nombre, port)
    raise SalidaBloqueada(f"Guardia de salida: {nombre} no esta en la lista permitida")


def _connect(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6):
        host = address[0]
        if not _es_loopback(host) and host not in _estado.get("ips_permitidas", set()):
            _registrar(host, address[1])
            raise SalidaBloqueada(f"Guardia de salida: conexion a {host} bloqueada")
    return _original_connect(self, address)


def instalar(dominios_permitidos, auditoria=None):
    # Ignora proxies del sistema: toda salida debe pasar por esta guardia
    for var in [v for v in os.environ if v.lower() in ("http_proxy", "https_proxy", "all_proxy")]:
        os.environ.pop(var)
    # urllib tambien lee proxies del registro de Windows: se instala un opener sin proxies
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({})))
    _estado["permitidos"] = set(dominios_permitidos)
    _estado["auditoria"] = auditoria
    _estado["ips_permitidas"] = set()  # se llena al resolver un dominio permitido
    socket.getaddrinfo = _getaddrinfo
    socket.socket.connect = _connect


def bloqueos() -> int:
    return _estado["bloqueos"]
