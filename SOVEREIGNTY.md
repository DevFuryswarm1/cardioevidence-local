# Revisión de soberanía — CardioEvidence Local

## 1. Afirmación de localidad

**Local-first y offline-capable.** La inferencia del modelo, el lote de registros, las skills,
la política, el log de auditoría y la tabla de evidencia se procesan y guardan en el equipo.
La tarea completa se ejecutó con el Wi-Fi desactivado (prueba L5). No afirmamos "100 % privado":
un modelo local no basta para garantizar soberanía (ver sección 4).

## 2. Inventario de componentes (10 de 13 locales en ejecución)

| Componente | ¿Local? | Nota |
|---|---|---|
| Modelo Qwen2.5-1.5B-Instruct INT4 (OpenVINO IR) | Sí | Hash SHA-256 en `MODEL_MANIFEST.json` |
| Runtime OpenVINO GenAI 2026.5 (incrustado) | Sí | Sin servidor de modelos |
| Tokenizador OpenVINO | Sí | |
| Skills `SKILL.md` | Sí | Hash en `skills/MANIFEST.sha256` |
| Política `policy.toml` | Sí | Bloqueada / ajustable |
| Redacción de datos personales | Sí | Antes de llamar al modelo |
| Datos del lote (sintéticos) | Sí | `data/` |
| Log de auditoría | Sí | Solo hashes, nunca el texto |
| Tabla de evidencia | Sí | Requiere aprobación humana |
| API local opcional | Sí | Solo `127.0.0.1:8765` |
| Búsqueda PubMed (opcional, desactivada) | **No** | Envía la consulta a NCBI (EE. UU.) |
| Descarga del modelo y datos de calibración | **No** | Hugging Face, una sola vez |
| Instalación de paquetes | **No** | PyPI, una sola vez |

## 3. Qué datos sí salen de la máquina

| Flujo | Cuándo | Qué sale | Control |
|---|---|---|---|
| PyPI | Instalación | Nombres y versiones de paquetes, IP | Versiones fijadas; SBOM |
| Hugging Face | Conversión del modelo | Nombre del modelo y del dataset de calibración (wikitext-2), IP | Una sola vez; después `HF_HUB_OFFLINE=1` |
| Telemetría de OpenVINO/optimum | Al usar `optimum-cli` si no se desactiva | Estadísticas anónimas de uso (se observó un intento de conexión a `www.google-analytics.com` durante una conversión de prueba) | `opt_in_out --opt_out` antes de convertir; dentro del agente, la guardia de salida bloquearía ese dominio |
| PubMed | Solo con `usar_pubmed = true` | Texto de la consulta | Dominio único permitido en la política bloqueada |
| Sistema operativo y otros programas | Siempre | Fuera del alcance del agente | No controlado (limitación) |

Los registros, los resultados y los logs **no** salen en ninguna de las corridas medidas:
`salidas_bloqueadas = 0` durante la tarea y la prueba sin red terminó los 10 registros.

## 4. Por qué un modelo local no basta para la soberanía

- El modelo y el código vienen de terceros (Qwen/Alibaba vía Hugging Face, paquetes de PyPI):
  la soberanía depende de la cadena de suministro, por eso el SBOM y los hashes.
- La guardia de salida solo controla el proceso de Python; el sistema operativo u otras
  aplicaciones pueden enviar datos.
- Los datos en reposo (`out/`, `logs/`) no están cifrados por el agente y los datos en uso no se
  procesan en un entorno de ejecución confiable (TEE).
- Un humano puede copiar la tabla de evidencia a un servicio en la nube.

## 5. Decisión de liberación

**Liberación condicionada: APTO para uso con datos sintéticos o públicos (artículos científicos)
en un equipo personal; NO APTO para datos de pacientes reales.**

Se basa en evidencia, no en confianza:

| Criterio | Evidencia | Cumple |
|---|---|---|
| Funciona sin red | L5: 10/10 registros con Wi-Fi apagado | Sí |
| No expone puertos a la red | L2, L3, `netstat`: solo 127.0.0.1 | Sí |
| No envía datos personales al modelo | Mitigación: 1 → 0 | Sí (patrones conocidos) |
| Resiste la inyección de prueba | B3 | Sí (1 caso) |
| Exactitud suficiente | B1: 9/10 en 10 casos sintéticos | Parcial: muestra pequeña |
| Integridad del modelo y del paquete | R2, R4, `SHA256SUMS.txt` | Sí |

**Qué impediría liberarlo en un entorno real (clínico o institucional):** validación con
registros reales y un conjunto de prueba mucho mayor; cifrado de `out/` y `logs/`; autenticación
en la API local; revisión legal de protección de datos (LFPDPPP) y aprobación de un comité;
verificación de firmas de paquetes y del modelo.
