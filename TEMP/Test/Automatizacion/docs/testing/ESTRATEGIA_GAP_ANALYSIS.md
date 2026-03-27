# 🔍 Estrategia de Gap Analysis: Bugs vs. Regresión

Este documento centraliza la inteligencia para el análisis de cobertura de pruebas basado en datos históricos.

## 📖 Glosario de Términos y Criterios

Para asegurar la precisión del análisis en Gemini/Antigravity, se definen los siguientes criterios:

### 1. Definición de Prioridades (Mapping)
* **Highest / Critical:** Errores que bloquean el flujo principal (ej: no se puede finalizar una orden, error de cálculo de impuestos). *Acción: Requieren automatización inmediata en Fase 1.*
* **High:** Errores en funcionalidades importantes pero con alternativas (ej: visualización incorrecta de productos). *Acción: Automatizar en Fase 2.*
* **Medium / Low:** Errores cosméticos o de usabilidad menor. *Acción: Mantener como pruebas manuales a menos que sean muy recurrentes.*

### 2. Criterios de "Match" (Cobertura)
Se considera que un Test Case **cubre** un bug si:
* El **Folder Path** coincide con el módulo del bug (ej: "Pagos" vs "Error en Pasarela").
* Los **Tags** del caso de prueba (ej: B2B, B2C) coinciden con el entorno donde ocurrió el bug.
* El **Title** describe la validación lógica que falló en el incidente.

### 3. Fases de Automatización
* **Fase 1:** Alta prioridad, ejecución crítica para el negocio.
* **Fase 2:** Estabilidad y regresión extendida.

### 4. Reglas de Etiquetado de Dependencias (NUEVO)
Gemini debe identificar si la causa raíz de un bug proviene de un sistema externo para categorizar la prueba:
* **SAP:** Si el bug menciona sincronización de RUT, stock proveniente de ERP, o validaciones de clientes B2B/B2C en el backend.
* **Imgix / CDN:** Si el bug menciona caché de imágenes, duplicidad de assets o problemas de carga de archivos multimedia.
* **Acción:** Estos casos deben sugerirse como "Pruebas de Integración (E2E)" y no solo como funcionales aisladas.

### 5. Criterios de Reutilización de Casos Existentes (Smart Reuse)
Antes de crear un nuevo test case, Gemini debe intentar reutilizar uno existente si cumple con:
1. **Mismo Módulo y Tags:** El folder path y las etiquetas coinciden.
2. **Lógica Similar:** El bug es una variación del mismo flujo (ej: "Error en Pago con Visa" vs "Error en Pago con Mastercard").
* **Acción:** En lugar de crear uno nuevo, Gemini debe sugerir una **variante** o **parámetro adicional** para el caso existente.

---

## 🤖 Prompt Maestro para Gemini (Modo Planning)

> **Instrucción:** Actúa como Senior QA Automation Engineer. Analiza `HistoricoBugs.csv` y `AutomatizaciónRegresión.csv` usando el glosario y las reglas de dependencias.
>
> **Paso 1: Clasificación y Diagnóstico**
> * Clasifica cada bug por `Priority` y asigna una "Categoría Funcional".
> * **Identificación de Origen:** Indica si el bug tiene una dependencia externa (SAP, Imgix, etc.) basándote en la descripción.
>
> **Paso 2: Gap Analysis (Cruce de Datos)**
> * Cruza los incidentes con los `Test Case ID` de la regresión.
> * Determina el % de cobertura actual. 
> * Identifica "Zonas Rojas": Módulos con muchos bugs pero pocos casos de prueba (ej. si hay 5 bugs de búsqueda y 0 casos de búsqueda).
>
> **Paso 3: Plan de Acción y Sugerencias**
> * Para los bugs NO cubiertos, propón un Test Case que incluya:
>    * **Título y Prioridad.**
>    * **Tipo de Prueba:** (Funcional, Integración SAP, o Performance/Caché).
>    * **Justificación:** Por qué este caso evitaría la regresión del bug original.
> * **Optimización:** Si un bug es "Highest" y no tiene cobertura, recomiéndalo para la "Fase 1 - Sprint Inmediato".
---

## 📑 Historial de Análisis
| Fecha | Archivos Analizados | Cobertura % | Observaciones |
| :--- | :--- | :--- | :--- |
| [Fecha] | v1_bugs, v1_plan | - | - |