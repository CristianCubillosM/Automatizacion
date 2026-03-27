# Manual Técnico: QA Gap Analyzer Automation

Este documento detalla la arquitectura y el funcionamiento del sistema de automatización de análisis de brechas de cobertura (Gap Analysis) entre bugs históricos y la suite de regresión automatizada, utilizando inteligencia artificial (Gemini 2.5 Flash).

---

## 1. Arquitectura del Sistema (3 Fases)

Para optimizar el uso de tokens y la precisión de la IA, el proceso se divide en tres etapas independientes pero encadenadas:

### Fase 1: Enriquecimiento Clínico (Summarization)
*   **Input:** `HistoricoBugs.csv` (Descripciones largas y ruidosas).
*   **Proceso:** Gemini extrae el "Core" del incidente y detecta automáticamente etiquetas de dependencias críticas (SAP, Imgix) basándose en palabras clave.
*   **Output:** `HistoricoBugs_Summarized.csv`.

### Fase 2: Análisis de Brecha (Gap Analysis)
*   **Input:** Bugs Resumidos + `AutomatizacionRegresion.csv`.
*   **Proceso:** Gemini actúa como un **Senior QA Automation Engineer**, cruzando el contexto de los casos existentes con cada bug. Aplica lógica de **Smart Reuse** (reutilización inteligente) para sugerir modificaciones a casos existentes antes que crear nuevos.
*   **Output:** `Resultados_GapAnalysis.csv` (En formato JSON parseable).

### Fase 3: Generación de Reporte Ejecutivo
*   **Input:** Resultados de Fase 2.
*   **Proceso:** Consolidación de métricas (Porcentaje de cobertura, conteo por prioridad) y redacción de un plan de acción estratégico.
*   **Output:** `Reporte_Ejecutivo.md`.

---

## 2. Diagrama de Interacción y Flujo

```mermaid
sequenceDiagram
    autonumber
    participant U as Usuario/CSV
    participant G as Gap Analyzer (Python)
    participant C as Checkpoint (Disco)
    participant API as Gemini API (Google)

    Note over G: Inicio de Pipeline (--mock o PROD)

    rect rgb(240, 240, 255)
    Note right of G: FASE 1: RESUMEN DE BUGS
    G->>C: ¿Existe HistoricoBugs_Summarized.csv?
    C-->>G: Sí (Carga IDs procesados)
    loop Por cada Bug pendiente
        G->>API: System Prompt + Data (Bug Raw)
        alt Éxito
            API-->>G: Resumen Core + Dependencias
            G->>C: Guardado Incremental (Append Row)
        else Error 429 / Quota
            API-->>G: 429 RESOURCE_EXHAUSTED
            G->>U: Log: "Progreso guardado. Ejecuta mañana"
            G->>G: sys.exit(0)
        end
    end
    end

    rect rgb(240, 255, 240)
    Note right of G: FASE 2: ANÁLISIS DE BRECHAS (GAP)
    G->>C: Leer Bugs Resumidos + Regresión
    loop Por cada Bug sin cruce
        G->>API: Contexto Regresión + Bug
        API-->>G: JSON (Estado, Match, Propuesta)
        G->>C: Guardado Incremental (Append Row)
    end
    end

    rect rgb(255, 245, 230)
    Note right of G: FASE 3: REPORTE EJECUTIVO
    G->>C: Carga Resultados Consolidados
    G->>API: Tabla de Resultados
    API-->>G: Markdown Estratégico
    G->>C: Escritura Final: Reporte_Ejecutivo.md
    end
```

---

## 3. Resiliencia y Checkpointing (Smart Resume)

El script implementa un sistema de **Checkpointing Incremental**. A diferencia de un script tradicional que guarda todo al final, el `gap_analyzer` escribe en el disco **registro por registro**.

*   **Detección de Estado:** Al arrancar, el script lee los archivos de salida generados anteriormente y filtra automáticamente los `Issue keys` que ya tienen respuesta.
*   **Beneficio:** Si la conexión a internet falla o se agota la cuota diaria (Rate Limit) de tu API Key de Gemini, no pierdes lo avanzado. Al volver a ejecutar el comando, el script continuará exactamente en la fila donde se quedó.

---

## 4. Configuración y Ejecución

### Requisitos:
*   Python 3.x
*   Librería `google-genai` (SDK moderno)
*   Variable de entorno `GEMINI_API_KEY` en un archivo `.env`.

### Comandos:
| Modo | Comando | Descripción |
| :--- | :--- | :--- |
| **Prueba** | `python3 src/gap_analyzer.py --mock` | Usa archivos pequeños de prueba en `/csv/mock/` |
| **Producción** | `python3 src/gap_analyzer.py` | Procesa los archivos maestros en `/csv/` |

---

## 5. Manejo de Límites (429 Rate Limit)

El script está configurado para respetar la cuota del nivel gratuito de Gemini (15 solicitudes por minuto en Flash 2.5). 
Si aun así se alcanza el límite absoluto diario, el script arrojará un mensaje claro indicando el error del servidor de Google y cerrará el programa de forma segura, garantizando que el `Checkpoint` esté al día.
