import pandas as pd
import re
import os
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
import database
import nlp_tagger

def parse_csv_file(file_path: str) -> Optional[pd.DataFrame]:
    """Helper to load a CSV file into DataFrame safely."""
    try:
        if os.path.exists(file_path):
            return pd.read_csv(file_path)
    except Exception:
        pass
    return None

def run_automated_reconciliation_scan(project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Automated Data Integrity Audit Scanner scoped to a specific project.
    Cross-examines ingested documents in SQLite for:
    1. Timesheet vs. System Activity Log Contradictions (e.g., 0 hours logged vs >0 active hits).
    2. Chronological Paradoxes (Document Date far future timestamp).
    """
    from datetime import timedelta
    database.purge_duplicate_reconciliation_flags(project_id)
    docs = database.get_all_documents(project_id=project_id)
    existing_flags = database.get_all_reconciliations(project_id=project_id)
    existing_keys = {(f["source_file_1"], f["discrepancy_type"], f["date_ref"]) for f in existing_flags}
    new_flags = []
    
    # 1. Chronological Paradox Check (Absurd Far-Future dates > 1 year out)
    one_year_future = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d")
    for doc in docs:
        doc_date = doc.get("doc_date")
        ingestion_ts = doc.get("ingestion_timestamp", "")[:10]  # YYYY-MM-DD
        
        if doc_date and ingestion_ts:
            if doc_date > "2030-01-01" or doc_date > one_year_future:
                discrepancy_type = "Chronological Paradox (Future Date)"
                key_tuple = (doc["file_name"], discrepancy_type, doc_date)
                if key_tuple not in existing_keys:
                    flag_data = {
                        "project_id": project_id,
                        "discrepancy_type": discrepancy_type,
                        "source_file_1": doc["file_name"],
                        "source_file_2": "System Clock",
                        "date_ref": doc_date,
                        "detail_1": f"Document claims date: {doc_date}",
                        "detail_2": f"Ingested on: {ingestion_ts}. Document date is > 1 year in the future.",
                        "severity": "HIGH",
                        "status": "FLAGGED",
                        "notes": "Possible document backdating or metadata tampering.",
                        "created_at": datetime.now().isoformat()
                    }
                    flag_id = database.insert_reconciliation_flag(flag_data)
                    flag_data["id"] = flag_id
                    new_flags.append(flag_data)
                    existing_keys.add(key_tuple)

    # 2. Check for Timesheet vs Activity Log Contradictions across uploaded CSVs
    timesheet_docs = [d for d in docs if "timebutler" in d["file_name"].lower() or "timesheet" in d["file_name"].lower() or "zeiterfassung" in d["file_name"].lower() or "hours" in d["file_name"].lower()]
    activity_docs = [d for d in docs if "activity" in d["file_name"].lower() or "log" in d["file_name"].lower() or "audit" in d["file_name"].lower()]
    whatsapp_docs = [d for d in docs if "whatsapp" in d["file_name"].lower() or "chat" in d["file_name"].lower() or "WhatsApp" in d.get("extracted_text", "")]

    if timesheet_docs and activity_docs:
        for ts_doc in timesheet_docs:
            for act_doc in activity_docs:
                flags = reconcile_timesheet_vs_activity(ts_doc, act_doc, project_id=project_id)
                new_flags.extend(flags)

    if timesheet_docs and whatsapp_docs:
        for ts_doc in timesheet_docs:
            for wa_doc in whatsapp_docs:
                flags = reconcile_whatsapp_vs_timesheet(wa_doc, ts_doc, project_id=project_id)
                new_flags.extend(flags)

    # 3. OCR & Document Extraction Quality Audit
    ocr_flags = reconcile_ocr_and_extraction_integrity(docs, project_id=project_id)
    new_flags.extend(ocr_flags)

    # 4. Un-annotated Scanned Images / Screenshots Audit
    manual_review_flags = reconcile_unannotated_scans_and_images(docs, project_id=project_id)
    new_flags.extend(manual_review_flags)

    return new_flags

def reconcile_file_references_and_annexes(docs: List[Dict[str, Any]], project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Cross-checks document texts and verbal notes for explicit references to other files or annexes.
    Flags missing referenced annexes or missing attached documents.
    """
    flags_created = []
    existing_flags = database.get_all_reconciliations(project_id=project_id)
    existing_keys = {(f["source_file_1"], f["discrepancy_type"], f["detail_1"]) for f in existing_flags}
    
    GERMAN_COMMON_WORDS_IGNORE = {
        "vertrag", "vertrages", "vertraglichen", "vertragsende", "vertraglich", "vertrags",
        "schreiben", "schreiben wurde", "schreiben vom", "betreff", "reff", "reffen", "doch", "jedoch",
        "dokumentiert", "dokumentierten", "dokumentation", "dokumente", "dokument", "file", "ref", "pdf",
        "docx", "csv", "txt", "html", "urteil", "beschluss", "protokoll", "referenzennummer", "referenznummer"
    }

    for d in docs:
        sentences = nlp_tagger.extract_key_sentences_and_references(d.get("extracted_text", ""))
        for s in sentences:
            if s["type"] == "CROSS_REFERENCE":
                for ref in s["file_references"]:
                    ref_clean = ref.strip().lower()
                    if ref_clean in GERMAN_COMMON_WORDS_IGNORE or len(ref_clean) < 4:
                        continue

                    # Check if referenced item matches any ingested file
                    is_found = any(ref_clean in fname or fname in ref_clean for fname in all_filenames)
                    
                    if not is_found:
                        discrepancy_type = "Referenced File or Annex Missing"
                        detail_1 = f"Document #{d['id']} ({d['file_name']}) references '{ref}'"
                        key_tuple = (d["file_name"], discrepancy_type, detail_1)
                        
                        if key_tuple not in existing_keys:
                            flag_data = {
                                "project_id": project_id,
                                "discrepancy_type": discrepancy_type,
                                "source_file_1": d["file_name"],
                                "source_file_2": f"Missing Ref: '{ref}'",
                                "date_ref": s["dates"][0] if s["dates"] else (d.get("doc_date") or datetime.now().strftime("%Y-%m-%d")),
                                "detail_1": detail_1,
                                "detail_2": f"Sentence: \"{s['sentence'][:150]}...\"",
                                "severity": "MEDIUM",
                                "status": "FLAGGED",
                                "notes": f"Missing physical exhibit or annex in project vault: '{ref}'.",
                                "created_at": datetime.now().isoformat()
                            }
                            flag_id = database.insert_reconciliation_flag(flag_data)
                            flag_data["id"] = flag_id
                            flags_created.append(flag_data)

    return flags_created

def generate_master_evidence_timeline(project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Aggregates all 4 evidence types into a unified, chronological timeline matrix:
    - Pure Evidence Documents
    - Key Sentences / Quoted Claims
    - Verbal Notes / Witness Statements
    - Integrity Discrepancy Flags
    """
    docs = database.get_all_documents(project_id=project_id)
    recs = database.get_all_reconciliations(project_id=project_id)
    notes = database.get_all_case_notes(project_id=project_id)

    timeline_items = []

    # 1. Pure Evidence Documents
    for d in docs:
        ddate = d.get("doc_date") or d.get("ingestion_timestamp", "")[:10]
        timeline_items.append({
            "timeline_date": ddate if ddate else "2026-01-01",
            "evidence_type": "PURE_EVIDENCE",
            "badge_color": "🟢 Pure Evidence File",
            "title": f"Document Ingested: {d['file_name']}",
            "source": f"Doc #{d['id']} ({d['file_version']})",
            "category": d.get("compliance_category", "General"),
            "content": f"**Category:** {d['compliance_category']} | **SHA-256:** `{d['sha256_hash'][:12]}...`\n\n**Summary:** {d['summary']}",
            "raw_ref": d
        })

        # Extract Key Sentences for this document
        sentences = nlp_tagger.extract_key_sentences_and_references(d.get("extracted_text", ""))
        for s in sentences:
            sdate = s["dates"][0] if s["dates"] else ddate
            timeline_items.append({
                "timeline_date": sdate if sdate else "2026-01-01",
                "evidence_type": "KEY_SENTENCE",
                "badge_color": "🔵 Key Sentence Claim",
                "title": f"Key Excerpt ({s['type']}): {d['file_name']}",
                "source": f"Doc #{d['id']} (Sentence #{s['sentence_index']})",
                "category": d.get("compliance_category", "General"),
                "content": f"\"{s['sentence']}\"\n\n*(Financials: {', '.join(s['financials']) if s['financials'] else 'None'} | Refs: {', '.join(s['file_references']) if s['file_references'] else 'None'})*",
                "raw_ref": s
            })

    # 2. Verbal Notes / Witness Statements
    for n in notes:
        timeline_items.append({
            "timeline_date": n.get("date_ref") or n.get("created_at", "")[:10],
            "evidence_type": "VERBAL_NOTE",
            "badge_color": "🟡 Verbal Note / Statement",
            "title": f"Verbal Event: {n['title']}",
            "source": f"Case Note #{n['id']} ({n.get('note_type', 'Verbal Note')})",
            "category": n.get("note_type", "Verbal Statement"),
            "content": f"**Statement Type:** {n.get('note_type', 'Verbal')}\n\n{n['content']}",
            "raw_ref": n
        })

    # 3. Integrity Discrepancy Flags
    for r in recs:
        timeline_items.append({
            "timeline_date": r.get("date_ref") or r.get("created_at", "")[:10],
            "evidence_type": "DISCREPANCY_FLAG",
            "badge_color": "🔴 Integrity Flag",
            "title": f"[{r['severity']}] Discrepancy: {r['discrepancy_type']}",
            "source": f"Audit Scanner ({r['source_file_1']})",
            "category": f"Audit Severity: {r['severity']}",
            "content": f"**Discrepancy:** {r['detail_1']} vs {r['detail_2']}\n\n**Notes:** {r.get('notes', '')}",
            "raw_ref": r
        })

    # Sort chronologically
    timeline_items.sort(key=lambda x: x["timeline_date"], reverse=True)
    return timeline_items

def reconcile_ocr_and_extraction_integrity(docs: List[Dict[str, Any]], project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Scans project documents for OCR extraction defects, garbled text layers, 
    unreadable scanned pages, and critical legal document gaps (e.g. missing grounds/signatures).
    """
    import extraction
    flags_created = []
    existing_flags = database.get_all_reconciliations(project_id=project_id)
    existing_keys = {(f["source_file_1"], f["discrepancy_type"]) for f in existing_flags}

    CRITICAL_LEGAL_KEYWORDS = ["urteil", "beschluss", "klageschrift", "kündigung", "abfindung", "schuldig"]

    for d in docs:
        fname = d.get("file_name", "")
        fname_lower = fname.lower()
        extracted_text = d.get("extracted_text", "")
        engine_used = d.get("ocr_engine_used", "")

        quality = extraction.evaluate_text_quality(extracted_text)

        # Check for unfilled court form or missing signature defect (e.g. PKH / Prozesskostenhilfe / Antrag)
        is_form_doc = any(k in fname_lower for k in ["pkh", "prozesskostenhilfe", "formular", "antrag", "erklärung"])
        if is_form_doc and (quality["word_count"] < 40 or "unterschrift" not in extracted_text.lower()):
            discrepancy_type = "Unfilled Legal Form or Missing Signature Defect"
            key_tuple = (fname, discrepancy_type)
            if key_tuple not in existing_keys:
                flag_data = {
                    "project_id": project_id,
                    "discrepancy_type": discrepancy_type,
                    "source_file_1": fname,
                    "source_file_2": "Procedural Form Audit Engine",
                    "date_ref": d.get("doc_date") or datetime.now().strftime("%Y-%m-%d"),
                    "detail_1": f"Document ID #{d['id']} ({fname})",
                    "detail_2": f"Form fields or signature block appear un-filled or blank ({quality['word_count']} words detected).",
                    "severity": "HIGH",
                    "status": "FLAGGED",
                    "notes": "Unsigned or un-filled procedural court declaration (e.g., PKH financial form for LAG Rostock). Legally unwirksam if submitted blank.",
                    "created_at": datetime.now().isoformat()
                }
                flag_id = database.insert_reconciliation_flag(flag_data)
                flag_data["id"] = flag_id
                flags_created.append(flag_data)
                existing_keys.add(key_tuple)

        is_critical_doc = any(k in fname_lower for k in CRITICAL_LEGAL_KEYWORDS)
        is_unreadable = "UNREADABLE" in engine_used or quality["reason"] == "EMPTY_TEXT" or "No OCR Text Detected" in extracted_text or "Unreadable" in extracted_text
        is_garbled = quality["reason"] == "GARBLED_OR_NONPRINTABLE_TEXT" or quality["printable_ratio"] < 0.60 or (is_critical_doc and quality["word_count"] < 10)

        if is_unreadable or is_garbled:
            discrepancy_type = "OCR & Text Extraction Integrity Defect"
            key_tuple = (fname, discrepancy_type)

            if key_tuple not in existing_keys:
                if is_unreadable:
                    detail_msg = f"Critical extraction failure on {fname}. Scanned pages produced unreadable OCR output."
                    sev = "HIGH"
                else:
                    detail_msg = f"Low word count ({quality['word_count']} words) or garbled text quality score ({quality['quality_score']}) detected."
                    sev = "HIGH" if is_critical_doc else "MEDIUM"

                flag_data = {
                    "project_id": project_id,
                    "discrepancy_type": discrepancy_type,
                    "source_file_1": fname,
                    "source_file_2": f"OCR Engine ({engine_used})",
                    "date_ref": d.get("doc_date") or datetime.now().strftime("%Y-%m-%d"),
                    "detail_1": f"Document ID #{d['id']} ({fname})",
                    "detail_2": detail_msg,
                    "severity": sev,
                    "status": "FLAGGED",
                    "notes": f"Potential missing document grounds, formal signature defect, or scanned image extraction failure. Quality metrics: word_count={quality['word_count']}, printable_ratio={quality['printable_ratio']}.",
                    "created_at": datetime.now().isoformat()
                }
                flag_id = database.insert_reconciliation_flag(flag_data)
                flag_data["id"] = flag_id
                flags_created.append(flag_data)

    return flags_created

def reconcile_timesheet_vs_activity(ts_doc: Dict[str, Any], act_doc: Dict[str, Any], project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Cross-examines a timesheet document against an activity log document for a project.
    Flags dates where Timesheet = 0 hours but Activity Log = >0 hits/events.
    """
    ts_df = parse_csv_file(ts_doc.get("file_path", ""))
    act_df = parse_csv_file(act_doc.get("file_path", ""))
    
    flags_created = []

    if ts_df is None or act_df is None:
        return flags_created

    # Normalize column names to lowercase
    ts_df.columns = [str(c).strip().lower() for c in ts_df.columns]
    act_df.columns = [str(c).strip().lower() for c in act_df.columns]

    # Find date columns
    ts_date_col = next((c for c in ts_df.columns if 'date' in c or 'datum' in c or 'day' in c), None)
    ts_hours_col = next((c for c in ts_df.columns if 'hour' in c or 'stunden' in c or 'duration' in c or 'time' in c), None)

    act_date_col = next((c for c in act_df.columns if 'date' in c or 'datum' in c or 'timestamp' in c), None)
    act_hits_col = next((c for c in act_df.columns if 'hit' in c or 'count' in c or 'event' in c or 'action' in c or 'login' in c), None)

    if not ts_date_col or not ts_hours_col or not act_date_col:
        return flags_created

    # Build date map for activity log
    act_map = {}
    for _, row in act_df.iterrows():
        raw_date = str(row[act_date_col])[:10]
        # Normalize date to YYYY-MM-DD
        dates, norm_date = nlp_tagger.parse_dates_from_text(raw_date)
        d_key = norm_date if norm_date else raw_date
        
        hits = 1
        if act_hits_col and str(row[act_hits_col]).isdigit():
            hits = int(row[act_hits_col])
            
        act_map[d_key] = act_map.get(d_key, 0) + hits

    # Check timesheet rows against activity map
    existing_flags = database.get_all_reconciliations(project_id=project_id)
    existing_keys = {(f["source_file_1"], f["source_file_2"], f["date_ref"]) for f in existing_flags}

    for _, row in ts_df.iterrows():
        raw_ts_date = str(row[ts_date_col])[:10]
        dates, norm_ts_date = nlp_tagger.parse_dates_from_text(raw_ts_date)
        d_key = norm_ts_date if norm_ts_date else raw_ts_date
        
        try:
            val_str = str(row[ts_hours_col]).replace(',', '.').replace('h', '').strip()
            hours = float(val_str)
        except ValueError:
            hours = 0.0

        activity_hits = act_map.get(d_key, 0)

        # Contradiction criteria: 0 hours claimed on timesheet, but >0 activity log hits recorded!
        if hours == 0 and activity_hits > 0:
            key_tuple = (ts_doc["file_name"], act_doc["file_name"], d_key)
            if key_tuple not in existing_keys:
                flag_data = {
                    "project_id": project_id,
                    "discrepancy_type": "Timesheet vs. Activity Log Contradiction",
                    "source_file_1": ts_doc["file_name"],
                    "source_file_2": act_doc["file_name"],
                    "date_ref": d_key,
                    "detail_1": f"Timesheet ({ts_doc['file_name']}): 0.0 hours logged",
                    "detail_2": f"Activity Log ({act_doc['file_name']}): {activity_hits} system activity hits recorded",
                    "severity": "HIGH",
                    "status": "FLAGGED",
                    "notes": f"Unreported work activity or fraudulent 0-hour timesheet entry on {d_key}.",
                    "created_at": datetime.now().isoformat()
                }
                flag_id = database.insert_reconciliation_flag(flag_data)
                flag_data["id"] = flag_id
                flags_created.append(flag_data)

    return flags_created

def reconcile_whatsapp_vs_timesheet(wa_doc: Dict[str, Any], ts_doc: Dict[str, Any], project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Cross-examines a WhatsApp transcript against a timesheet document.
    Flags dates where employee logged 0 hours or leave on timesheet but sent WhatsApp chat messages.
    """
    ts_df = parse_csv_file(ts_doc.get("file_path", ""))
    flags_created = []

    if ts_df is None or not wa_doc.get("extracted_text"):
        return flags_created

    ts_df.columns = [str(c).strip().lower() for c in ts_df.columns]
    ts_date_col = next((c for c in ts_df.columns if 'date' in c or 'datum' in c or 'day' in c), None)
    ts_hours_col = next((c for c in ts_df.columns if 'hour' in c or 'stunden' in c or 'duration' in c or 'time' in c), None)

    if not ts_date_col or not ts_hours_col:
        return flags_created

    wa_text = wa_doc["extracted_text"]
    wa_dates, _ = nlp_tagger.parse_dates_from_text(wa_text)

    existing_flags = database.get_all_reconciliations(project_id=project_id)
    existing_keys = {(f["source_file_1"], f["source_file_2"], f["date_ref"]) for f in existing_flags}

    for _, row in ts_df.iterrows():
        raw_ts_date = str(row[ts_date_col])[:10]
        dates, norm_ts_date = nlp_tagger.parse_dates_from_text(raw_ts_date)
        d_key = norm_ts_date if norm_ts_date else raw_ts_date

        try:
            val_str = str(row[ts_hours_col]).replace(',', '.').replace('h', '').strip()
            hours = float(val_str)
        except ValueError:
            hours = 0.0

        if hours == 0 and d_key in wa_dates:
            key_tuple = (wa_doc["file_name"], ts_doc["file_name"], d_key)
            if key_tuple not in existing_keys:
                flag_data = {
                    "project_id": project_id,
                    "discrepancy_type": "WhatsApp Chat Activity on 0-Hour Leave Date",
                    "source_file_1": wa_doc["file_name"],
                    "source_file_2": ts_doc["file_name"],
                    "date_ref": d_key,
                    "detail_1": f"WhatsApp Chat ({wa_doc['file_name']}): Messages active on {d_key}",
                    "detail_2": f"Timesheet ({ts_doc['file_name']}): 0.0 hours / leave claimed on {d_key}",
                    "severity": "HIGH",
                    "status": "FLAGGED",
                    "notes": f"Potential work-related messaging during declared sick leave or 0-hour absence on {d_key}.",
                    "created_at": datetime.now().isoformat()
                }
                flag_id = database.insert_reconciliation_flag(flag_data)
                flag_data["id"] = flag_id
                flags_created.append(flag_data)

    return flags_created

def run_custom_crosscheck(project_id: int, term_1: str, term_2: str) -> List[Dict[str, Any]]:
    """
    Scans project documents for instances where term_1 and term_2 appear in distinct documents
    or co-occur on matching timeline dates.
    """
    docs = database.get_all_documents(project_id=project_id)
    t1 = term_1.lower().strip()
    t2 = term_2.lower().strip()

    matches_t1 = [d for d in docs if t1 in d["file_name"].lower() or t1 in d["extracted_text"].lower() or t1 in d["summary"].lower()]
    matches_t2 = [d for d in docs if t2 in d["file_name"].lower() or t2 in d["extracted_text"].lower() or t2 in d["summary"].lower()]

    custom_flags = []

    for d1 in matches_t1:
        for d2 in matches_t2:
            if d1["id"] != d2["id"]:
                date_match = (d1["doc_date"] and d1["doc_date"] == d2["doc_date"])
                date_str = d1["doc_date"] or d2["doc_date"] or datetime.now().strftime("%Y-%m-%d")
                
                flag_data = {
                    "project_id": project_id,
                    "discrepancy_type": f"Custom Crosscheck Match ('{term_1}' vs '{term_2}')",
                    "source_file_1": d1["file_name"],
                    "source_file_2": d2["file_name"],
                    "date_ref": date_str,
                    "detail_1": f"Doc 1 ({d1['file_name']}): Contains '{term_1}' [{d1['compliance_category']}]",
                    "detail_2": f"Doc 2 ({d2['file_name']}): Contains '{term_2}' [{d2['compliance_category']}]" + (" (Exact Date Match!)" if date_match else ""),
                    "severity": "HIGH" if date_match else "MEDIUM",
                    "status": "FLAGGED",
                    "notes": f"Crosscheck query for '{term_1}' and '{term_2}' flagged related evidence across files.",
                    "created_at": datetime.now().isoformat()
                }
                flag_id = database.insert_reconciliation_flag(flag_data)
                flag_data["id"] = flag_id
                custom_flags.append(flag_data)

    return custom_flags

def reconcile_unannotated_scans_and_images(docs: List[Dict[str, Any]], project_id: int = 1) -> List[Dict[str, Any]]:
    """
    Scans project documents for scanned images, screenshots, or low-confidence OCR files
    that have not yet been manually described by the user.
    """
    flags_created = []
    existing_flags = database.get_all_reconciliations(project_id=project_id)
    existing_keys = {(f["source_file_1"], f["discrepancy_type"]) for f in existing_flags}

    for d in docs:
        fname = d.get("file_name", "")
        needs_review = d.get("needs_manual_review", 0)
        manual_desc = d.get("manual_description", "").strip()

        if needs_review == 1 and not manual_desc:
            discrepancy_type = "Un-annotated Scanned Image / Low OCR Confidence"
            key_tuple = (fname, discrepancy_type)
            if key_tuple not in existing_keys:
                flag_data = {
                    "project_id": project_id,
                    "discrepancy_type": discrepancy_type,
                    "source_file_1": fname,
                    "source_file_2": "Manual Review Prompt Engine",
                    "date_ref": d.get("doc_date") or datetime.now().strftime("%Y-%m-%d"),
                    "detail_1": f"Document ID #{d['id']} ({fname})",
                    "detail_2": "Image / scanned exhibit requires manual review or text description.",
                    "severity": "MEDIUM",
                    "status": "FLAGGED",
                    "notes": "Use the Document Inspector & Image Viewer tool to view the document and provide a manual description.",
                    "created_at": datetime.now().isoformat()
                }
                flag_id = database.insert_reconciliation_flag(flag_data)
                flag_data["id"] = flag_id
                flags_created.append(flag_data)
                existing_keys.add(key_tuple)

    return flags_created
