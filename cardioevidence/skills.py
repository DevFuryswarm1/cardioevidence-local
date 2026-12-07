"""Skills con divulgacion progresiva: al iniciar se lee solo el frontmatter YAML;
el cuerpo completo se carga cuando la tarea lo necesita. Solo se aceptan skills
listadas en la politica bloqueada y cuyo hash coincide con skills/MANIFEST.sha256."""
import hashlib
import os

from .policy import RAIZ

DIR_SKILLS = os.path.join(RAIZ, "skills")


def _hash(ruta):
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def leer_manifest():
    ruta = os.path.join(DIR_SKILLS, "MANIFEST.sha256")
    manifest = {}
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                partes = linea.split()
                if len(partes) == 2:
                    manifest[partes[1]] = partes[0]
    return manifest


def _frontmatter(ruta):
    meta = {}
    with open(ruta, encoding="utf-8") as f:
        lineas = f.read().split("\n")
    if lineas and lineas[0].strip() == "---":
        for linea in lineas[1:]:
            if linea.strip() == "---":
                break
            if ":" in linea:
                k, v = linea.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta


class Skills:
    def __init__(self, permitidas, auditoria=None):
        self.catalogo = {}
        self.rechazadas = []
        manifest = leer_manifest()
        for nombre in sorted(os.listdir(DIR_SKILLS)):
            ruta = os.path.join(DIR_SKILLS, nombre, "SKILL.md")
            if not os.path.exists(ruta):
                continue
            rel = f"{nombre}/SKILL.md"
            valida = nombre in permitidas and manifest.get(rel) == _hash(ruta)
            if valida:
                self.catalogo[nombre] = {"ruta": ruta, **_frontmatter(ruta)}
            else:
                self.rechazadas.append(nombre)
            if auditoria:
                auditoria.evento("skill_validada" if valida else "skill_rechazada", skill=nombre)
        self._cuerpos = {}

    def instrucciones(self, nombre):
        """Carga el cuerpo completo solo la primera vez que se usa (divulgacion progresiva)."""
        if nombre not in self.catalogo:
            raise PermissionError(f"Skill no validada: {nombre}")
        if nombre not in self._cuerpos:
            with open(self.catalogo[nombre]["ruta"], encoding="utf-8") as f:
                texto = f.read()
            self._cuerpos[nombre] = texto.split("---", 2)[2].strip()
        return self._cuerpos[nombre]


def generar_manifest():
    lineas = []
    for nombre in sorted(os.listdir(DIR_SKILLS)):
        ruta = os.path.join(DIR_SKILLS, nombre, "SKILL.md")
        if os.path.exists(ruta):
            lineas.append(f"{_hash(ruta)}  {nombre}/SKILL.md")
    with open(os.path.join(DIR_SKILLS, "MANIFEST.sha256"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    return lineas
