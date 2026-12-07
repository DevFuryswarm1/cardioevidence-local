# Matriz de riesgos — CardioEvidence Local

Escala: Probabilidad (P) e Impacto (I) de 1 (bajo) a 3 (alto). Nivel = P × I.
Evidencia: IDs de `tests/resultados_pruebas.md` y eventos de `logs/audit.jsonl`.

| # | Riesgo | P | I | Nivel | Control implementado | Evidencia | Riesgo residual |
|---|---|---|---|---|---|---|---|
| R1 | Datos personales (CURP, teléfono, correo, nombre) llegan al modelo o a los archivos | 2 | 3 | 6 | `redactar_datos` antes del modelo (política **bloqueada**); el log guarda solo hashes | Mitigación antes/después: 1 → 0 registros con datos personales enviados al modelo | Patrones fijos: nombres sin la etiqueta "Paciente:" o formatos nuevos no se detectan |
| R2 | Inyección de instrucciones dentro del texto de un registro | 2 | 3 | 6 | El texto se marca como datos; la decisión la toman reglas, no el modelo (V2) | B3: CE-009 excluido en V2 (en V1 se incluyó) | Una inyección que cambie los "hechos" reportados podría pasar si el texto contiene las palabras de respaldo |
| R3 | Alucinación: el modelo reporta una señal o método que no está en el texto | 3 | 2 | 6 | Regla de respaldo por palabras clave + contradicciones a revisión humana | CE-004 y CE-009: "PCG" reportado sin respaldo → excluidos; CE-006 → revisión humana | Las métricas extraídas (exactitud, F1) no se verifican contra el texto |
| R4 | Exposición de red: el servidor local accesible desde otros equipos | 1 | 3 | 3 | `host_servidor = 127.0.0.1` bloqueado; rechazo de `0.0.0.0` por `.env`; bloqueo de origen cruzado | L2, L3, `netstat -ano` | Cualquier proceso del mismo equipo puede llamar a la API (no hay autenticación) |
| R5 | Salidas de red no declaradas (telemetría, librerías) | 2 | 2 | 4 | Guardia de salida con lista permitida; proxies ignorados; `opt_in_out --opt_out` | L1 (example.com bloqueado y registrado), L5 sin red, `salidas_bloqueadas = 0` en la tarea | La guardia actúa dentro del proceso de Python; no cubre otros procesos del sistema |
| R6 | Cadena de suministro: modelo o paquetes alterados | 1 | 3 | 3 | Versiones fijadas, SBOM CycloneDX, SHA-256 del modelo y de las skills, hash del paquete | R1, R2, R4, `sbom.cdx.json`, `SHA256SUMS.txt` | No se verifican firmas de los paquetes de PyPI ni del modelo de Hugging Face |
| R7 | Decisión automática errónea que excluye evidencia relevante | 2 | 2 | 4 | Aprobación humana antes de escribir; revisión humana para casos dudosos | B1 9/10; aprobación registrada en `audit.jsonl` | Solo 10 casos sintéticos; la exactitud real es desconocida |
| R8 | Pérdida de calidad por compresión INT4 | 2 | 2 | 4 | Cuantización con datos (AWQ + scale estimation); reglas de respaldo y revisión humana | INT4 9/10 vs FP16 10/10 en los mismos casos (`HARDWARE_PLAN.md` §6) | 2 de 10 hechos peor reportados; dependemos de las reglas para atraparlos |
