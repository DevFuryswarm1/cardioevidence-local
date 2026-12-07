# Plan de hardware — CardioEvidence Local

## 1. Perfil de la máquina (`scripts/perfil_maquina.py`)

| Recurso | Valor |
|---|---|
| Sistema | Windows 11 (10.0.26300) |
| CPU | Intel Core i7-14700KF — 20 núcleos, 28 hilos, sin gráficos integrados |
| RAM | 63.8 GB (42.9 GB disponibles al perfilar) |
| GPU | NVIDIA GeForce RTX 4080 SUPER, 16 GB (OpenVINO la detecta como `GPU`, dGPU) |
| NPU | No disponible |
| Disco | SSD NVMe, 858 GB libres |
| Software | Python 3.14.5, OpenVINO 2026.5.0, OpenVINO GenAI 2026.5.0 |

## 2. Sistema actual y sistema propuesto

| | Actual (Proyecto 4) | Propuesto (este proyecto) |
|---|---|---|
| Modelo | Gemini en la nube (API de Google) | Qwen2.5-1.5B-Instruct INT4 en la CPU local |
| Orquestación | LangGraph en Google Colab | Agente Python con skills y reglas, en la PC |
| Datos | Los resúmenes viajan a la API | Los resúmenes no salen del equipo |
| Red | Obligatoria | Opcional (funciona sin red) |
| Costo por uso | Por token | Cero después de la instalación |

**Recorrido de una solicitud:** `python run_agent.py` → la política se carga (bloqueada/ajustable)
→ se instala la guardia de salida → se validan las skills por hash → `leer_lote` lee
`data/lote_sintetico.jsonl` → por registro: `redactar_datos` quita CURP, teléfono, correo y nombre
→ `cribar` (skill *cribado*): el modelo reporta señal, uso de IA y tipo con JSON forzado por esquema
→ reglas de `reglas.py` deciden *incluir / excluir / revisión humana* → si incluye, `extraer`
(skill *extraccion*) llena la tabla → resumen de latencia y memoria → aprobación humana →
`escribir_tabla` crea `out/tabla_evidencia.csv`; cada paso queda en `logs/audit.jsonl`.

## 3. Modelo, precisión y compresión

- **Modelo:** [Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)
  (1.54 mil millones de parámetros, licencia Apache 2.0, multilingüe con español, contexto de 32 k).
  Se eligió el modelo más pequeño de la familia que sigue un esquema JSON en español; la tarea son
  textos cortos (≈ 670 tokens de entrada por registro).
- **Conversión:** `optimum-cli export openvino --weight-format int4` (NNCF). Para este modelo optimum
  aplica una compresión con datos: AWQ + *scale estimation* calibradas con wikitext-2.
- **Resultado:** 76 % de los parámetros en INT4 asimétrico (grupo de 128), 24 % en INT8
  (embeddings y capas sensibles), 0 % en float.

| | Original (BF16/FP16) | OpenVINO IR INT4 |
|---|---|---|
| Tamaño de pesos | 3.09 GB (`model.safetensors`) | 0.98 GB (`openvino_model.bin`) |
| Reducción | — | 3.1 veces |

## 4. Runtime y dispositivo

- **OpenVINO GenAI incrustado** (`LLMPipeline`) en lugar de OVMS: hay una sola aplicación y un
  solo usuario, así que servir el modelo por HTTP agregaría un puerto y un proceso sin beneficio.
  OVMS convendría si varios agentes compartieran el modelo. El modo `--servir` expone solo el
  cribado en `127.0.0.1` para integraciones locales.
- **Dispositivo: CPU.** Se probó la hipótesis *"si cambio a la GPU (RTX 4080), la latencia por
  registro baja a menos de la mitad con las mismas decisiones"*:

| Dispositivo | Carga del modelo | Latencia por registro | Decisiones |
|---|---|---|---|
| CPU i7-14700KF | 2.8 s | 4.2 s | referencia |
| GPU RTX 4080 SUPER (plugin GPU de OpenVINO) | 21.4 s | 20.1 s | 10/10 iguales |

  **Hipótesis refutada:** la GPU fue 4.8 veces más lenta. El plugin GPU de OpenVINO está optimizado
  para GPUs Intel; con NVIDIA usa OpenCL genérico y compila los kernels al vuelo
  ("105 warnings generated"). Aprovechar la RTX requeriría otro runtime (CUDA), fuera del alcance de
  OpenVINO; se descartó para mantener un solo runtime auditable.

## 5. Estimación de memoria y medición

| Concepto | Estimación |
|---|---|
| Pesos INT4 | 0.92 GiB |
| Caché KV (28 capas × 2 cabezas KV × 128 × 2 bytes ≈ 28 KB/token; ≈ 800 tokens) | < 0.05 GB |
| Runtime OpenVINO, tokenizador, Python | ≈ 1 GB |
| **Total estimado** | **≈ 2 GB** |
| **Medido (RAM del proceso)** | **2.3 GB** (FP16: 6.45 GB) |

Cabe con amplitud en 64 GB. **Opción en la nube si no cupiera** (p. ej. un equipo de 8 GB que
necesitara un modelo de 7 B): OVMS en una VM con CPU Intel Xeon dentro de la red institucional,
expuesto solo por VPN, y enviando únicamente registros públicos o anonimizados; se perdería la
operación sin red.

## 6. ¿Qué se perdió al comprimir y cómo se comprobó?

Mismo lote de 10 registros, mismo código, CPU:

| | INT4 | FP16 |
|---|---|---|
| Aciertos de cribado | 9/10 | 10/10 |
| Velocidad de generación | 32 tok/s | 17 tok/s |
| Latencia por registro | 4.4 s | 8.7 s |
| RAM del proceso | 2.3 GB | 6.45 GB |

INT4 reportó peor 2 de 10 hechos: en CE-006 dijo que no usa IA (aunque nombró HMM + SVM) y en
CE-009 alucinó "PCG" en una resonancia magnética. Las reglas los atraparon (revisión humana y
exclusión), por lo que no hubo decisiones erróneas automáticas. Se conserva INT4: el doble de
rápido, un tercio de la memoria y el mismo resultado final con revisión humana.

## 7. Latencia como limitación

4.4 s por registro en CPU: un lote de 100 registros tarda ≈ 7 min frente a 18.2 h del proceso
manual (Proyecto 1), pero el modelo no es interactivo en tiempo real y la primera respuesta tarda
≈ 1.6 s por el procesamiento del prompt.
