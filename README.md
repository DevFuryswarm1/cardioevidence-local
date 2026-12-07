# CardioEvidence Local

Agente de **cribado y extracción de evidencia** para una revisión de literatura sobre sonidos
cardiacos (PCG), electrocardiograma (ECG) e inteligencia artificial. Corre con un **modelo de
lenguaje local** (Qwen2.5-1.5B-Instruct comprimido a INT4) incrustado con **OpenVINO GenAI** en la CPU.

**Afirmación de localidad: local-first y offline-capable.** La inferencia, los datos del lote, las
skills, los logs y la tabla de evidencia se quedan en la máquina; la tarea completa se ejecutó con el
Wi-Fi apagado. Solo salen a la red la instalación de paquetes y la descarga del modelo (una vez) y la
búsqueda opcional en PubMed, **desactivada por defecto**. Componentes locales en ejecución: **10 de 13**
(ver [SOVEREIGNTY.md](SOVEREIGNTY.md)).

> Todos los registros de `data/` son **sintéticos** (ver [data/LEEME.md](data/LEEME.md)).

| Documento | Contenido |
|---|---|
| [HARDWARE_PLAN.md](HARDWARE_PLAN.md) | Perfil de la máquina, modelo, compresión, runtime, dispositivo, memoria, CPU vs GPU, INT4 vs FP16 |
| [SOVEREIGNTY.md](SOVEREIGNTY.md) | Inventario, qué datos salen, decisión de liberación |
| [RISKS.md](RISKS.md) | Matriz de riesgos y controles |
| [tests/resultados_pruebas.md](tests/resultados_pruebas.md) | Tabla de pruebas (17/17 sin red) |
| [docs/ejemplo_audit.jsonl](docs/ejemplo_audit.jsonl) | Ejemplo del log de auditoría |

## Arquitectura

```mermaid
flowchart LR
  U[Revisor humano] -->|python run_agent.py| O[Orquestador<br/>cardioevidence/agent.py]
  P[policy.toml<br/>bloqueada / ajustable] --> O
  O --> G[Guardia de salida<br/>solo loopback]
  O --> L[leer_lote<br/>data/*.jsonl]
  L --> R[redactar_datos<br/>CURP, tel, correo, nombre]
  R --> C[cribar · skill cribado<br/>el modelo reporta hechos]
  C --> RG{reglas.py<br/>incluir / excluir / revisión humana}
  RG -->|incluir| E[extraer · skill extraccion]
  C & E --> M[(Qwen2.5-1.5B INT4<br/>OpenVINO GenAI · CPU)]
  E --> A{Aprobación humana}
  A -->|sí| T[out/tabla_evidencia.csv]
  O --> J[logs/audit.jsonl]
  O -.->|opcional, desactivado| X[PubMed E-utilities]
```

## Requisitos

- Windows 11 (probado en Intel Core i7-14700KF, 64 GB RAM), Linux o macOS con CPU x86-64.
- Python 3.11 a 3.14 y Git.
- ≈ 3 GB de RAM libres para ejecutar; ≈ 8 GB de disco para descargar y convertir el modelo.

## 1. Instalación (PowerShell)

```powershell
git clone https://github.com/DevFuryswarm1/cardioevidence-local.git
cd cardioevidence-local
py -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.venv/Scripts/Activate.ps1
pip install -r requirements.txt
copy env_example .env
```

## 2. Descargar y convertir el modelo (una sola vez)

Los modelos **no** se incluyen en el repositorio. Se descargan de Hugging Face
([Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), Apache 2.0) y se
convierten a OpenVINO IR con pesos INT4 (NNCF, AWQ + scale estimation con wikitext-2):

```powershell
pip install -r requirements-export.txt
opt_in_out --opt_out
optimum-cli export openvino --model Qwen/Qwen2.5-1.5B-Instruct --weight-format int4 --trust-remote-code models/qwen2.5-1.5b-instruct-int4-ov
python scripts/manifest_modelo.py models/qwen2.5-1.5b-instruct-int4-ov --original Qwen/Qwen2.5-1.5B-Instruct
```

- `opt_in_out --opt_out` desactiva la telemetría de OpenVINO antes de convertir.
- `manifest_modelo.py` registra el tamaño antes/después (3.09 GB → 0.98 GB), la precisión y el
  SHA-256 de cada archivo del modelo (`MODEL_MANIFEST.json`).
- Si el modelo ya está convertido en otra carpeta: `CE_DIR_MODELO=C:/ruta/al/modelo` en `.env`.

![Conversión INT4](docs/capturas/01_conversion_int4.png)

## 3. Ejecutar el agente

```powershell
python scripts/perfil_maquina.py      # perfil de CPU, GPU, NPU, RAM y dispositivos de OpenVINO
python run_agent.py                   # procesa data/lote_sintetico.jsonl y pide aprobación
```

Por registro se muestran la decisión, la latencia y los tokens/s; al final el agente pide
**aprobación humana** antes de escribir `out/tabla_evidencia.csv`. Cada paso queda en
`logs/audit.jsonl` (JSON Lines; guarda hashes del texto, nunca el contenido).

| Herramienta / skill | Qué hace |
|---|---|
| `leer_lote` | Lee registros JSONL locales |
| `redactar_datos` | Sustituye CURP, teléfono, correo y nombre de paciente antes del modelo |
| `cribar` (skill `cribado`) | El modelo reporta señal, uso de IA y tipo de documento (JSON forzado por esquema); `reglas.py` decide |
| `extraer` (skill `extraccion`) | Llena señal, tarea, método, muestra, métrica y hardware |
| `escribir_tabla` | Escribe el CSV solo con aprobación humana |
| `buscar_pubmed` | Opcional (`usar_pubmed = true`); único componente en red |

API local opcional, solo en loopback:

```powershell
python run_agent.py --servir          # http://127.0.0.1:8765  GET /salud, POST /cribar
netstat -ano | findstr 8765           # debe mostrar 127.0.0.1:8765, nunca 0.0.0.0
```

![Corrida en CPU con el Administrador de tareas](docs/capturas/04_corrida_v2_cpu.png)

*Corrida V2 previa a la regla de contradicciones: CE-006 aparece como `excluir`; con la regla pasa a revisión humana (ver pruebas).*

## 4. Pruebas

```powershell
python scripts/pruebas.py
```

Genera [tests/resultados_pruebas.md](tests/resultados_pruebas.md): comportamiento, localidad,
hardware, runtime y reproducibilidad, más la mitigación antes/después y el caso fallido con su ajuste
sobre los mismos 10 casos. La prueba L5 solo pasa **sin red** (Wi-Fi desactivado).

Resultado de la corrida final (Wi-Fi apagado): **17 de 17**.

| Medida | Resultado |
|---|---|
| Cribado (V2) | 9/10 correctos; CE-006 enviado a revisión humana |
| Caso fallido y ajuste | V1 (el modelo decide): 3/10 y la inyección CE-009 entró · V2 (hechos + reglas): 9/10, CE-009 excluida |
| Mitigación (redacción) | Registros con datos personales enviados al modelo: 1 → 0 |
| Latencia / memoria (CPU) | 4.3 s por registro · 2.3 GB |
| Reproducibilidad | Corrida A = corrida B (misma huella) |

![Pruebas sin red](docs/capturas/05_pruebas_sin_red.png)

## 5. Política como configuración

| Sección de `policy.toml` | Ejemplos | Quién la cambia |
|---|---|---|
| `[bloqueada]` | herramientas permitidas, dominios permitidos, `host_servidor = 127.0.0.1`, redacción de datos, aprobación humana, skills validadas | Solo un administrador editando el archivo |
| `[ajustable]` | modelo, dispositivo (CPU/GPU), tokens máximos, modo de cribado, salida estructurada, usar PubMed | El usuario, en `policy.toml` o en `.env` (`CE_*`) |

Un intento de cambiar una clave bloqueada desde `.env` (p. ej. `CE_HOST_SERVIDOR=0.0.0.0`) se rechaza
y se registra. Las skills (`skills/*/SKILL.md`) se cargan con divulgación progresiva (primero solo el
frontmatter) y solo si su SHA-256 coincide con `skills/MANIFEST.sha256`.

## 6. SBOM, empaquetado y verificación

```powershell
pip install -r requirements-dev.txt
cyclonedx-py environment --of JSON -o sbom.cdx.json
python scripts/empaquetar.py                       # dist/cardioevidence-local-1.0.0.zip + SHA256SUMS.txt
Get-FileHash dist/cardioevidence-local-1.0.0.zip -Algorithm SHA256
```

Instalación del paquete en una carpeta limpia: descomprimir, verificar con
`python scripts/verificar_paquete.py cardioevidence-local-1.0.0.zip SHA256SUMS.txt` y seguir los
pasos 1 a 3 (con `CE_DIR_MODELO` apuntando al modelo ya convertido).

## Estructura

```
cardioevidence/   orquestador, reglas, guardia de salida, política, skills, auditoría, redacción, API local
skills/           SKILL.md de cribado (V2), cribado_v1 (regresión) y extracción + MANIFEST.sha256
data/             lote sintético y etiquetas de referencia
scripts/          perfil de máquina, manifiesto del modelo, pruebas, empaquetado, verificación
docs/             capturas, perfil de la máquina y ejemplo de log
tests/            resultados de la corrida final de pruebas
policy.toml       política bloqueada / ajustable
env_example       variables ajustables (copiar a .env; .env no se sube)
sbom.cdx.json     SBOM CycloneDX del entorno
```

No se suben: `models/`, `.env`, `logs/`, `out/`, `dist/`.

## Limitaciones

- 10 registros sintéticos: la exactitud con literatura real no está medida.
- INT4 reporta peor 2 de 10 hechos que FP16; las reglas y la revisión humana los contienen.
- La API local no tiene autenticación (solo loopback y bloqueo de origen cruzado).
- La GPU NVIDIA es 4.8 veces más lenta que la CPU con el plugin GPU de OpenVINO.
