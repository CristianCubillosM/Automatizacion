import os
import sys
import time
import pandas as pd
from google import genai
from google.genai import types
import json

# ==========================================
# CONFIGURATION
# ==========================================
api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    try:
        from dotenv import load_dotenv
        load_dotenv()
        api_key = os.environ.get("GEMINI_API_KEY")
    except ImportError:
        pass

if not api_key:
    print("WARNING: GEMINI_API_KEY environment variable not found. ")

client = None
if api_key:
    client = genai.Client(api_key=api_key)

MODEL_NAME = 'gemini-2.5-flash' # O gemini-1.5-flash

# Pricing (Approx March 2026 - Gemini 2.5/2.0 Flash)
PRICE_INPUT_1M = 0.30  # USD por 1M tokens
PRICE_OUTPUT_1M = 2.50 # USD por 1M tokens

# Global Token Tracker
class TokenTracker:
    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0

    def add(self, response):
        if hasattr(response, 'usage_metadata'):
            self.input_tokens += response.usage_metadata.prompt_token_count
            self.output_tokens += response.usage_metadata.candidates_token_count

    def get_summary(self):
        cost_in = (self.input_tokens / 1_000_000) * PRICE_INPUT_1M
        cost_out = (self.output_tokens / 1_000_000) * PRICE_OUTPUT_1M
        total = cost_in + cost_out
        return {
            "total_input": self.input_tokens,
            "total_output": self.output_tokens,
            "cost_in_usd": cost_in,
            "cost_out_usd": cost_out,
            "total_cost_usd": total
        }

    def print_report(self, phase_name="GLOBAL"):
        report = self.get_summary()
        print(f"\n--- REPORTE DE CONSUMO TOKEN ({phase_name}) ---")
        print(f"  Total Input Tokens:  {report['total_input']:,}")
        print(f"  Total Output Tokens: {report['total_output']:,}")
        print(f"  Costo Input ($):     ${report['cost_in_usd']:.6f}")
        print(f"  Costo Output ($):    ${report['cost_out_usd']:.6f}")
        print(f"  COSTO TOTAL ESTIMADO: ${report['total_cost_usd']:.4f} USD")
        print("-" * 40)

tracker = TokenTracker()


PHASE_1_SYSTEM_PROMPT = """
Actúa como un Analista de QA técnico. Tu objetivo es resumir la descripción de un reporte de bug.
Extrae la esencia del problema (Core) en 2-3 líneas máximas.
IMPORTANTE - REGLA DE ETIQUETADO DE DEPENDENCIAS:
- Si la descripción original menciona lentitud, sincronización de RUT, stock o B2B/backend de facturación, debes incluir "DEPENDENCIA: SAP" en el resumen.
- Si menciona errores de carga de imágenes, caché o miniatura, debes incluir "DEPENDENCIA: Imgix" en el resumen.
Devuelve ÚNICAMENTE el texto del resumen, sin saludos ni explicaciones extra.
"""

PHASE_2_SYSTEM_PROMPT = """
Actúa como un Senior QA Automation Engineer.
Tarea: Analizar si un Bug Histórico está cubierto por el Inventario de Casos de Regresión proporcionado en formato CSV.
Reglas de "Match" (Para considerar que el Bug está CUBIERTO):
1. El Folder Path del Caso de Prueba coincide contextualmente con el módulo del Bug.
2. Los Tags del Caso de Prueba coinciden con el entorno del Bug.
3. El Title describe una validación que habría prevenido el incidente.
Regla de Reutilización (Smart Reuse):
Si no hay un match exacto, pero existe un caso en el mismo Folder Path/Módulo que testea algo similar (ej. Validar Tarjeta vs Validar Efectivo), marca el bug de todas formas como NO CUBIERTO, pero en la propuesta sugiere "MODIFICAR/AMPLIAR" el Test Case existente agregando un parámetro extra en lugar de crear uno desde cero.

Debes devolver tu respuesta ESTRICTAMENTE en este formato JSON:
{
  "estado": "CUBIERTO" o "NO CUBIERTO",
  "categoria_funcional": "Nombre del Módulo o Área afectada (ej. Checkout, Catálogo)",
  "test_case_id_match": "ID del caso de prueba que lo cubre (NULL si no está cubierto)",
  "nueva_propuesta": {
     "titulo": "Título de caso sugerido (NULL si ya está cubierto)",
     "prioridad": "Alta, Media o Baja",
     "tipo_prueba": "Funcional, E2E (si tiene dependencia), etc",
     "justificacion": "Razón breve"
  }
}
"""

PHASE_3_SYSTEM_PROMPT = """
Actúa como un Estratega de QA / QA Lead.
Te voy a proveer un archivo CSV o JSON con el resultado de un análisis de brechas (Gap Analysis) entre bugs históricos y una suite de pruebas.
Debes crear un "Reporte Ejecutivo" en formato Markdown que contenga exactamente tres secciones:
1. Resumen Ejecutivo: Conteo de bugs por Prioridad y Categoría Funcional (Usa markdown tables).
2. Métrica de Cobertura: Porcentaje exacto de bugs cubiertos vs bugs huérfanos.
3. Plan de Acción: Lista en formato tabla de los nuevos Test Cases propuestos o casos a modificar, con su justificación y prioridad.
No incluyas explicaciones extras, solo entrega el informe documentado en Markdown.
"""

def save_incremental(df_row, output_csv):
    """Guarda una sola fila incrementalmente en el CSV."""
    file_exists = os.path.isfile(output_csv)
    df_row.to_csv(output_csv, mode='a', header=not file_exists, index=False)

def handle_api_error(e, phase_name, bug_id="N/A"):
    error_msg = str(e).lower()
    if '429' in error_msg or 'quota' in error_msg or 'exhausted' in error_msg:
        print(f"\n---> [RESPUESTA DEL SERVIDOR DE GOOGLE GEMINI]:")
        print(f"{error_msg}\n")
        print(f"[!] LÍMITE DE API ALCANZADO (Rate Limit / Quota Exceeded) en Bug {bug_id}.")
        print(f"[!] El progreso de la {phase_name} se ha guardado de forma segura.")
        print("[!] Por favor, vuelve a ejecutar el script más tarde o mañana para reanudar automáticamente desde donde se detuvo.")
        sys.exit(0)
    else:
        print(f"  [ERROR] {phase_name} | Fallo inesperado en Bug {bug_id}: {e}")
        return "Error de Procesamiento"

def run_phase_1_summarization(input_csv, output_csv):
    print(f"\n--- FASE 1: Resumiendo Bugs de {input_csv} ---")
    df = pd.read_csv(input_csv)
    
    if 'Description' not in df.columns or 'Summary' not in df.columns or 'Issue key' not in df.columns:
        raise ValueError("El CSV proporcionado no contiene las columnas requeridas 'Issue key', 'Summary' y/o 'Description'")

    # CHECKPOINTING LOGIC (Smart Resume)
    processed_keys = set()
    if os.path.exists(output_csv):
        try:
            df_existing = pd.read_csv(output_csv)
            if 'Issue key' in df_existing.columns and 'Summary_AI' in df_existing.columns:
                valid_summaries = df_existing[df_existing['Summary_AI'].notna() & (df_existing['Summary_AI'] != 'Error de Procesamiento')]
                processed_keys = set(valid_summaries['Issue key'].astype(str))
                print(f"  [Resume] Archivo {output_csv} detectado. Saltando {len(processed_keys)} bugs ya procesados.")
        except pd.errors.EmptyDataError:
            pass

    config = types.GenerateContentConfig(system_instruction=PHASE_1_SYSTEM_PROMPT)
    
    bugs_to_process = df[~df['Issue key'].astype(str).isin(processed_keys)]
    if bugs_to_process.empty:
        print("  Todos los bugs ya fueron resumidos previamente.")
        return output_csv

    for index, row in bugs_to_process.iterrows():
        bug_id = row['Issue key']
        bug_title = row['Summary']
        bug_desc = row['Description'] if pd.notna(row['Description']) else "Sin descripción"
        prompt = f"Bug Título: {bug_title}\nDescripción Cruda:\n{bug_desc}"
        
        try:
            print(f"  Procesando Bug: {bug_title} ({bug_id})...")
            print(f"\n--- SYSTEM INSTRUCTION (FASE 1) ---\n{PHASE_1_SYSTEM_PROMPT}")
            print(f"\n--- USER PROMPT (FASE 1) ---\n{prompt}\n------------------------------\n")
            response = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=config)
            tracker.add(response)
            summary_ai = response.text.strip()
            
            # Save incremental row
            row_dict = row.to_dict()
            row_dict['Summary_AI'] = summary_ai
            save_incremental(pd.DataFrame([row_dict]), output_csv)
            
            # Google Free Tier limits are extremely tight (e.g. 15 R.P.M). We sleep 16s.
            time.sleep(16) 
        except Exception as e:
            handle_api_error(e, "Fase 1", bug_id)
            
            # If not rate limit, save error and continue
            row_dict = row.to_dict()
            row_dict['Summary_AI'] = "Error de Procesamiento"
            save_incremental(pd.DataFrame([row_dict]), output_csv)
            
    tracker.print_report("FASE 1: Summarization")
            
    print(f"Fase 1 completada. Archivo guardado incrementalmente en {output_csv}")
    return output_csv

def run_phase_2_gap_analysis(bugs_csv, regression_csv, output_csv):
    print(f"\n--- FASE 2: Analizando Brechas y Cobertura ---")
    df_bugs = pd.read_csv(bugs_csv)
    df_reg = pd.read_csv(regression_csv)
    
    # We force JSON matching the format
    config = types.GenerateContentConfig(
        system_instruction=PHASE_2_SYSTEM_PROMPT,
        response_mime_type="application/json"
    )

    # CHECKPOINTING LOGIC (Smart Resume)
    processed_keys = set()
    if os.path.exists(output_csv):
        try:
            df_existing = pd.read_csv(output_csv)
            if 'Bug ID' in df_existing.columns and 'Estado' in df_existing.columns:
                valid_analysis = df_existing[df_existing['Estado'].notna() & (df_existing['Estado'] != 'JSON_ERROR') & (df_existing['Estado'] != 'ERROR')]
                processed_keys = set(valid_analysis['Bug ID'].astype(str))
                print(f"  [Resume] Archivo {output_csv} detectado. Saltando {len(processed_keys)} bugs cruzados.")
        except pd.errors.EmptyDataError:
            pass

    bugs_to_process = df_bugs[~df_bugs['Issue key'].astype(str).isin(processed_keys)]
    if bugs_to_process.empty:
        print("  Todos los resúmenes ya fueron cruzados mediante Gap Analysis.")
        return output_csv
    
    regression_context_str = df_reg[['Test Case ID', 'Title', 'Folder Path', 'Tags']].to_csv(index=False)
    
    for index, row in bugs_to_process.iterrows():
        bug_id = row['Issue key']
        bug_title = row['Summary']
        bug_summary_ai = row.get('Summary_AI', '')
        bug_priority = row['Priority']
        
        if bug_summary_ai == "Error de Procesamiento" or pd.isna(bug_summary_ai):
            print(f"  Saltando {bug_id} porque su resumen previo falló.")
            continue

        prompt = f"INVENTARIO DE CASOS DE REGRESIÓN:\n{regression_context_str}\n\n==============\nINCIDENTE A EVALUAR:\nTítulo: {bug_title}\nPrioridad: {bug_priority}\nResumen Clínico: {bug_summary_ai}"
        
        try:
            print(f"  Analizando cobertura para: {bug_title} ({bug_id})...")
            print(f"\n--- SYSTEM INSTRUCTION (FASE 2) ---\n{PHASE_2_SYSTEM_PROMPT}")
            response = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=config)
            tracker.add(response)
            
            try:
                json_data = json.loads(response.text)
                result_row = {
                    "Bug ID": bug_id,
                    "Title": bug_title,
                    "Priority": bug_priority,
                    "Estado": json_data.get("estado", "ERROR"),
                    "Categoria_Funcional": json_data.get("categoria_funcional", ""),
                    "Test_Case_Match": json_data.get("test_case_id_match", ""),
                    "Propuesta_Titulo": json_data.get("nueva_propuesta", {}).get("titulo", ""),
                    "Propuesta_Prioridad": json_data.get("nueva_propuesta", {}).get("prioridad", ""),
                    "Propuesta_Justificacion": json_data.get("nueva_propuesta", {}).get("justificacion", "")
                }
            except json.JSONDecodeError:
                print(f"  JSON parse error for {bug_title}")
                result_row = {"Bug ID": bug_id, "Title": bug_title, "Priority": bug_priority, "Estado": "JSON_ERROR"}
            
            # Save incremental
            save_incremental(pd.DataFrame([result_row]), output_csv)
            time.sleep(16)
        except Exception as e:
            handle_api_error(e, "Fase 2", bug_id)
            result_row = {"Bug ID": bug_id, "Title": bug_title, "Priority": bug_priority, "Estado": "ERROR"}
            save_incremental(pd.DataFrame([result_row]), output_csv)
    
    tracker.print_report("FASE 2: Gap Analysis")
            
    print(f"Fase 2 completada. Archivo de resultados guardado en {output_csv}")
    return output_csv

def run_phase_3_executive_report(gap_results_csv, output_report_path):
    print(f"\n--- FASE 3: Generando Reporte Ejecutivo ---")
    if not os.path.exists(gap_results_csv):
        print("  Saltando Fase 3: No hay resultados de Gap Analysis.")
        return

    df_res = pd.read_csv(gap_results_csv)
    # Check if there are valid results
    if df_res.empty or len(df_res[df_res['Estado'] != 'ERROR']) == 0:
        print("  Saltando Fase 3: Archivo de resultados está vacío o corrupto.")
        return

    # Checkpoint:
    if os.path.exists(output_report_path):
        print(f"  [Resume] El reporte final ya existe en {output_report_path}. Si quieres regenerarlo debes borrar ese archivo.")
        return

    results_str = df_res.to_csv(index=False)
    
    config = types.GenerateContentConfig(system_instruction=PHASE_3_SYSTEM_PROMPT)
    prompt = f"Analiza estos resultados brutos del cruce de pruebas y genera el reporte:\n\n{results_str}"
    
    try:
        print("  Esperando 10 segundos adicionales por Rate Limits...")
        time.sleep(10)
        print("  Solicitando redacción de reporte a Gemini...")
        print(f"\n--- SYSTEM INSTRUCTION (FASE 3) ---\n{PHASE_3_SYSTEM_PROMPT}")
        print(f"\n--- USER PROMPT (FASE 3) ---\n{prompt}\n------------------------------\n")
        response = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=config)
        
        tracker.add(response)
        
        with open(output_report_path, 'w', encoding='utf-8') as f:
            f.write(response.text)
            
        print(f"Fase 3 completada. Reporte generado en {output_report_path}")
        tracker.print_report("FASE 3: Executive Report")
    except Exception as e:
        handle_api_error(e, "Fase 3", "Reporte Ejecutivo")

# ==========================================
# MAIN EXECUTION
# ==========================================
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Automated QA Gap Analysis using Gemini API")
    parser.add_argument("--mock", action="store_true", help="Run with mock datasets inside csv/mock/")
    args = parser.parse_args()
    
    if args.mock:
        in_bugs = "csv/mock/HistoricoBugs_Mock.csv"
        in_reg = "csv/mock/AutomatizacionRegresion_Mock.csv"
        out_bugs_summ = "csv/mock/HistoricoBugs_Summarized.csv"
        out_gap_res = "csv/mock/Resultados_GapAnalysis.csv"
        out_report = "csv/mock/Reporte_Ejecutivo.md"
        print("INICIANDO EN MODO MOCK/PRUEBAS...")
    else:
        in_bugs = "csv/HistoricoBugs.csv"
        in_reg = "csv/AutomatizaciónRegresión.csv"
        out_bugs_summ = "csv/HistoricoBugs_Summarized.csv"
        out_gap_res = "csv/Resultados_GapAnalysis.csv"
        out_report = "csv/Reporte_Ejecutivo.md"
        print("INICIANDO EN MODO PRODUCCIÓN (Archivos completos)...")
        
    if not os.path.exists(in_bugs):
        print(f"ERROR: No se encontró {in_bugs}")
        sys.exit(1)
    if not os.path.exists(in_reg):
        print(f"ERROR: No se encontró {in_reg}")
        sys.exit(1)
        
    if not api_key:
        print("ERROR FATAL: Debes proveer GEMINI_API_KEY en variables de entorno o un archivo .env para usar el script.")
        sys.exit(1)
        
    print(f"Pipeline iniciado. Verificando API de Gemini... (Modelo {MODEL_NAME})\n")
    
    try:
        f1_out = run_phase_1_summarization(in_bugs, out_bugs_summ)
        f2_out = run_phase_2_gap_analysis(f1_out, in_reg, out_gap_res)
        run_phase_3_executive_report(f2_out, out_report)
        print("\n=== PROCESO TERMINADO CON ÉXITO ===")
        tracker.print_report("TOTAL PROYECTO")
        if os.path.exists(out_report):
            print(f"Puedes revisar el reporte final en: {out_report}")
    except Exception as e:
        print(f"Ejecución detenida por error: {e}")
