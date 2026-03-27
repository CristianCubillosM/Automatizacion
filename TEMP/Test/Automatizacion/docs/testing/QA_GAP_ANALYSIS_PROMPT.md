# Estrategia de Análisis de Brechas (Gap Analysis) - Automatización

Este documento contiene las instrucciones y el prompt para realizar el análisis de cobertura entre los incidentes históricos y la suite de regresión planificada.

## 📁 Archivos de Entrada Requeridos
1. `historicoBugs.csv`: Extraído de Jira/Bugtracker (Summary, Description, Priority, Date).
2. `AutomatizaciónRegresión.csv`: Inventario actual de casos de prueba.

## 🤖 Prompt para Gemini / Antigravity
Prompt para Antigravity: Análisis de Cobertura y Planificación de Regresión
Role: Actúa como un Senior QA Automation Engineer y Analista de Datos Estratégico. Tu objetivo es realizar un análisis de "Gap Analysis" entre fallos históricos y la suite de regresión actual para optimizar la estrategia de automatización.

Contexto:
Tengo dos archivos:

historicoBugs.csv: Contiene los incidentes reportados (Summary, Description, Priority, Fecha).

AutomatizaciónRegresión.csv: Contiene el plan de pruebas actual (Test Case ID, Title, Folder Path, Priority, Automation Status, Tags, etc.).

Tarea:

Paso 1: Clasificación del Histórico de Bugs

Analiza historicoBugs.csv. Clasifica cada bug según su Priority.

Crea una columna lógica llamada "Categoría Funcional" para cada bug. Para determinar la categoría, utiliza el Summary y la Description y busca coincidencias semánticas con los nombres de carpetas (Folder Path) o palabras clave en los títulos (Title) presentes en AutomatizaciónRegresión.csv.

Paso 2: Análisis de Cobertura (Cross-Analysis)

Cruza la lista de bugs clasificados con los casos de prueba de AutomatizaciónRegresión.csv.

Criterio de Cobertura: Un bug se considera "Cubierto" si existe un Test Case cuyo Title o Folder Path se relacione directamente con la causa raíz o el flujo descrito en el bug.

Determina cuántos incidentes están protegidos por la regresión actual y cuáles no.

Paso 3: Identificación de Gaps y Propuestas

Si el bug está cubierto: Indica qué Test Case ID lo detectaría en el futuro. Totaliza cuántos casos de la regresión actual son efectivos contra el histórico.

Si el bug NO está cubierto: Propón formalmente un nuevo Test Case. La propuesta debe incluir:

Título sugerido.

Prioridad (basada en el bug original).

Justificación de por qué es necesario para evitar la recurrencia.

Entregables esperados:

Resumen Ejecutivo: Una tabla con el conteo de bugs por Prioridad y Categoría Funcional.

Métrica de Cobertura: Porcentaje de bugs históricos cubiertos por la regresión actual vs. bugs "huérfanos".

Plan de Acción: Una lista detallada de los nuevos Test Cases propuestos para los gaps identificados, formateada para que pueda ser importada o revisada fácilmente.

Instrucción de Ejecución: Comienza analizando la estructura de ambos archivos y confírmame si hay alguna ambigüedad en las categorías antes de proceder con el cruce completo.

## 📊 Historial de Ejecuciones
| Fecha | Cobertura % | Bugs Huérfanos | Decisión Tomada |
| :--- | :--- | :--- | :--- |
| 2024-05-20 | 65% | 12 | Se crearon 8 nuevos scripts de Fase 1. |