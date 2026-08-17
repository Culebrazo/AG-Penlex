"""
DocVault i18n (Internationalization) System
Supports: English (EN - Default), German (DE), and Spanish (ES)
"""

TRANSLATIONS = {
    "EN": {
        "app_title": "🛡️ DocVault — Document Forensic & Analysis Tool",
        "active_workspace": "Active Project Workspace",
        "storage": "Storage Directory",
        "switch_workspace": "Switch Project:",
        "new_workspace": "➕ New Project Workspace",
        "case_name": "Project Name:",
        "case_notes": "Project Description / Notes:",
        "create_workspace": "Create Project Workspace",
        "no_projects_warning": "No active projects found. Please create a project to start ingesting documents.",
        "settings_purge": "⚙️ Settings & Purge Storage",
        "reset_app": "🚨 Reset All App Data & Projects",
        "metrics_docs": "📦 Documents Ingested",
        "metrics_comms": "✉️ Itemized Communications",
        "metrics_flags": "🚨 Integrity Audit Flags",
        "metrics_review": "👁️ Pending Manual Reviews",

        # Functional Clusters / Tabs
        "cluster_1_title": "📂 Document Ingestion & Itemization",
        "cluster_1_caption": "Upload emails (.eml, .msg), scanned exhibits, PDFs, screenshots, CSVs, or text files.",
        "cluster_2_title": "👁️ Document Inspector, Renamer & Manual Annotator",
        "cluster_2_caption": "View documents, describe low-confidence OCR images, rename files, recalculate hashes, and manage tags.",
        "cluster_3_title": "📜 Chain of Custody & Hash Ledger",
        "cluster_3_caption": "Cryptographically verified ledger with SHA-256 hashes and timestamp verifications.",
        "cluster_4_title": "🚨 Data Integrity & Discrepancy Audit",
        "cluster_4_caption": "Audits timeline paradoxes, missing document references, OCR defects, and duplicate uploads.",
        "cluster_5_title": "🎯 Fine-Tuned Export & LLM Context Generator",
        "cluster_5_caption": "Filter by date range, file type, tags, or review status, and export PDF briefs or LLM prompts in EN, DE, or ES.",

        # Manual Review & Renamer
        "manual_review_prompt": "⚠️ Low OCR Confidence / Image Scanned Exhibit — Manual Description Required",
        "save_manual_desc": "💾 Save Description & Mark Reviewed",
        "rename_doc_title": "✏️ Rename Document Title",
        "rehash_doc_title": "🔄 Recalculate File SHA-256 Hash",
        "tag_manager_title": "🏷️ Tag & Category Manager",

        # Action Buttons
        "btn_run_scan": "🔍 Run Automated Integrity Audit Scan",
        "btn_purge_fp": "🧹 Purge False Positive References",
        "btn_gen_package": "⚙️ Generate Report / Export Package",
        "btn_download": "📥 Download File",
        "ui_lang": "🌐 UI Language:",
        "report_lang": "📄 Report Output Language:",

        # Archetypes / Export Modes
        "arch_a": "🏛️ Human Briefing & PDF Report (A4 PDF, Document Ledger & Evidentiary Index)",
        "arch_b": "🤖 LLM Long-Context Export (Structured RAG Corpus for AI Prompting)",
        "arch_c": "📊 Tabular Data Export (CSV & JSON Datasets)",

        # Report Titles
        "rep_court_title": "DOCUMENT ANALYSIS AUDIT REPORT & EVIDENTIARY INDEX",
        "rep_lawyer_title": "STRATEGIC BRIEFING & ITEMIZATION THREADS",
        "rep_ai_prompt_header": "SYSTEM DIRECTIVE: YOU ARE ANALYZING A CRYPTOGRAPHICALLY VERIFIED DOCUMENT CORPUS."
    },

    "DE": {
        "app_title": "🛡️ DocVault — Dokumenten-Analyse & Auditing-Tool",
        "active_workspace": "Aktiver Projekt-Arbeitsbereich",
        "storage": "Speicherpfad",
        "switch_workspace": "Projekt wechseln:",
        "new_workspace": "➕ Neuer Projekt-Arbeitsbereich",
        "case_name": "Projekt-Name:",
        "case_notes": "Projekt-Beschreibung:",
        "create_workspace": "Projekt erstellen",
        "no_projects_warning": "Keine aktiven Projekte gefunden. Bitte erstellen Sie ein Projekt, um Dokumente zu erfassen.",
        "settings_purge": "⚙️ Einstellungen & Speicher löschen",
        "reset_app": "🚨 Alle App-Daten & Projekte zurücksetzen",
        "metrics_docs": "📦 Erfasste Dokumente",
        "metrics_comms": "✉️ Aufgeschlüsselte Kommunikationen",
        "metrics_flags": "🚨 Audit-Diskrepanzen",
        "metrics_review": "👁️ Ausstehende manuelle Prüfungen",

        # Functional Clusters / Tabs
        "cluster_1_title": "📂 Dokumenten-Ingestion & Aufschlüsselung",
        "cluster_1_caption": "E-Mails (.eml, .msg), Scans, PDFs, Screenshots, CSVs oder Textdateien hochladen.",
        "cluster_2_title": "👁️ Dokument-Inspektor, Umbenennung & Manuelle Annotation",
        "cluster_2_caption": "Dokumente ansehen, unleserliche OCR-Bilder beschreiben, Dateien umbenennen, Hashes prüfen und Tags verwalten.",
        "cluster_3_title": "📜 Chain of Custody & Hash-Register",
        "cluster_3_caption": "Kryptographisch verifiziertes Register mit SHA-256 Hashes und Zeitstempeln.",
        "cluster_4_title": "🚨 Datenintegritäts- & Diskrepanz-Audit",
        "cluster_4_caption": "Prüft auf Zeitstempel-Paradoxa, fehlende Referenzen, OCR-Fehler und Duplikate.",
        "cluster_5_title": "🎯 Gezielter Export & LLM-Kontext-Generator",
        "cluster_5_caption": "Nach Datumsbereich, Dateityp, Tags oder Prüfstatus filtern und PDF-Berichte oder LLM-Prompts in EN, DE oder ES exportieren.",

        # Manual Review & Renamer
        "manual_review_prompt": "⚠️ Geringe OCR-Qualität / Bild-Scan — Manuelle Beschreibung erforderlich",
        "save_manual_desc": "💾 Beschreibung speichern & Als geprüft markieren",
        "rename_doc_title": "✏️ Dokumententitel umbenennen",
        "rehash_doc_title": "🔄 SHA-256 Hash neu berechnen",
        "tag_manager_title": "🏷️ Tags & Kategorien verwalten",

        # Action Buttons
        "btn_run_scan": "🔍 Automatischen Integritäts-Scan ausführen",
        "btn_purge_fp": "🧹 Falsch-positive Referenzen bereinigen",
        "btn_gen_package": "⚙️ Bericht / Export-Paket generieren",
        "btn_download": "📥 Herunterladen",
        "ui_lang": "🌐 UI-Sprache:",
        "report_lang": "📄 Bericht-Ausgabesprache:",

        # Archetypes / Export Modes
        "arch_a": "🏛️ Bericht für Personen & PDF-Dokumentation (A4 PDF mit Inhalts- & Anlagenverzeichnis)",
        "arch_b": "🤖 LLM Long-Context Export (Strukturierter RAG-Korpus für KI-Systeme)",
        "arch_c": "📊 Tabellarischer Datenexport (CSV & JSON Datensätze)",

        # Report Titles
        "rep_court_title": "DOKUMENTEN-ANALYSE AUDIT-BERICHT & ANLAGENVERZEICHNIS",
        "rep_lawyer_title": "STRATEGISCHES BRIEFING & KOMMUNIKATIONS-THREADS",
        "rep_ai_prompt_header": "SYSTEM-DIRECTIVE: DU ANALYSIERST EINEN KRYPTOGRAPHISCH VERIFIZIERTEN DOKUMENTEN-KORPUS."
    },

    "ES": {
        "app_title": "🛡️ DocVault — Herramienta de Análisis y Auditoría de Documentos",
        "active_workspace": "Espacio de Trabajo del Proyecto",
        "storage": "Ruta de Almacenamiento",
        "switch_workspace": "Cambiar Proyecto:",
        "new_workspace": "➕ Nuevo Proyecto",
        "case_name": "Nombre del Proyecto:",
        "case_notes": "Descripción del Proyecto:",
        "create_workspace": "Crear Proyecto",
        "no_projects_warning": "No se encontraron proyectos activos. Cree un proyecto para comenzar a cargar documentos.",
        "settings_purge": "⚙️ Configuración y Purgar Datos",
        "reset_app": "🚨 Restablecer Todos los Datos y Proyectos",
        "metrics_docs": "📦 Documentos Cargados",
        "metrics_comms": "✉️ Comunicaciones Desglosadas",
        "metrics_flags": "🚨 Discrepancias de Auditoría",
        "metrics_review": "👁️ Revisiones Manuales Pendientes",

        # Functional Clusters / Tabs
        "cluster_1_title": "📂 Ingesta y Desglose de Documentos",
        "cluster_1_caption": "Cargue correos (.eml, .msg), escaneos, PDFs, capturas de pantalla, CSVs o archivos de texto.",
        "cluster_2_title": "👁️ Inspector, Renombrado y Anotación Manual",
        "cluster_2_caption": "Visualice documentos, describa imágenes de baja confianza OCR, renombre archivos, verifique hashes y gestione etiquetas.",
        "cluster_3_title": "📜 Registro de Cadena de Custodia y Hashes",
        "cluster_3_caption": "Registro verificado criptográficamente con hashes SHA-256 y sellos de tiempo.",
        "cluster_4_title": "🚨 Auditoría de Integridad de Datos y Discrepancias",
        "cluster_4_caption": "Audita paradojas temporales, referencias faltantes, fallos de OCR y duplicados.",
        "cluster_5_title": "🎯 Exportación Ajustada y Generador de Contexto LLM",
        "cluster_5_caption": "Filtre por rango de fechas, tipo de archivo, etiquetas o estado de revisión, y exporte informes PDF o prompts LLM en EN, DE o ES.",

        # Manual Review & Renamer
        "manual_review_prompt": "⚠️ Baja Confianza OCR / Imagen Escaneada — Descripción Manual Requerida",
        "save_manual_desc": "💾 Guardar Descripción y Marcar como Revisado",
        "rename_doc_title": "✏️ Renombrar Título del Documento",
        "rehash_doc_title": "🔄 Recalcular Hash SHA-256 del Archivo",
        "tag_manager_title": "🏷️ Gestor de Etiquetas y Categorías",

        # Action Buttons
        "btn_run_scan": "🔍 Ejecutar Auditoría de Integridad",
        "btn_purge_fp": "🧹 Purgar Referencias Falsos Positivos",
        "btn_gen_package": "⚙️ Generar Informe / Paquete de Exportación",
        "btn_download": "📥 Descargar Archivo",
        "ui_lang": "🌐 Idioma de Interfaz:",
        "report_lang": "📄 Idioma del Reporte de Salida:",

        # Archetypes / Export Modes
        "arch_a": "🏛️ Reporte en PDF para Humanos (PDF A4 con Índice Probatorio y Resumen)",
        "arch_b": "🤖 Exportación de Gran Contexto para LLM (Corpus RAG Estructurado)",
        "arch_c": "📊 Exportación de Datos Tabulares (Datasets CSV y JSON)",

        # Report Titles
        "rep_court_title": "INFORME DE AUDITORÍA DE ANÁLISIS DOCUMENTAL E ÍNDICE",
        "rep_lawyer_title": "BRIEFING ESTRATÉGICO HILOS DE COMUNICACIÓN",
        "rep_ai_prompt_header": "DIRECTIVA DE SISTEMA: ESTÁS ANALIZANDO UN CORPUS DOCUMENTAL VERIFICADO CRIPTOGRÁFICAMENTE."
    }
}

def get_text(key: str, lang: str = "EN", **kwargs) -> str:
    """Retrieves localized text string for specified language (EN, DE, ES)."""
    lang_code = lang.upper().strip() if lang else "EN"
    if lang_code not in TRANSLATIONS:
        lang_code = "EN"

    val = TRANSLATIONS[lang_code].get(key, TRANSLATIONS["EN"].get(key, key))
    if kwargs:
        try:
            val = val.format(**kwargs)
        except Exception:
            pass
    return val
