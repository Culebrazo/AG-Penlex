import hashlib
import os
import re
from datetime import datetime
from typing import Dict, Any, Tuple
import database

BASE_STORAGE_DIR = "storage"

def ensure_project_storage_dir(project_id: int) -> str:
    """Ensure project-specific physical vault directory exists."""
    project_dir = os.path.join(BASE_STORAGE_DIR, "projects", f"project_{project_id}")
    os.makedirs(project_dir, exist_ok=True)
    return project_dir

def compute_sha256(file_bytes: bytes) -> str:
    """Calculate cryptographic SHA-256 hash of raw file content."""
    sha256 = hashlib.sha256()
    sha256.update(file_bytes)
    return sha256.hexdigest()

def process_file_upload(
    file_name: str, 
    file_bytes: bytes, 
    project_id: int = 1,
    force_overwrite: bool = False,
    custom_category: str = "",
    custom_tags: str = ""
) -> Tuple[Dict[str, Any], bool]:
    """
    Processes uploaded file for a specific project workspace:
    1. Computes SHA-256 hash for Chain of Custody.
    2. Handles versioning if same name with different hash exists (-v2, -v3) within project.
    3. Saves raw file to project-isolated storage folder.
    4. Registers metadata in database.
    Returns (doc_dict, is_new_record).
    """
    project_dir = ensure_project_storage_dir(project_id)
    
    sha256_hash = compute_sha256(file_bytes)
    file_size = len(file_bytes)
    ingestion_ts = datetime.now().isoformat(timespec='seconds')
    
    base_name, ext = os.path.splitext(file_name)
    file_type = ext.lstrip('.').lower() if ext else 'unknown'

    # Check 1: Exact Hash match (Duplicate upload in project)
    if not force_overwrite:
        existing_hash_doc = database.get_document_by_hash(sha256_hash, project_id=project_id)
        if existing_hash_doc:
            existing_hash_doc["chain_of_custody_status"] = "DUPLICATE_IDENTICAL_HASH"
            return existing_hash_doc, False

    # Check 2: Filename collision with different hash -> Versioning within project
    existing_versions = database.get_documents_by_original_name(file_name, project_id=project_id)
    version_num = len(existing_versions) + 1
    file_version = f"v{version_num}"

    if version_num > 1:
        saved_file_name = f"{base_name}-v{version_num}{ext}"
    else:
        saved_file_name = file_name

    file_path = os.path.join(project_dir, saved_file_name)
    with open(file_path, "wb") as f:
        f.write(file_bytes)

    # Determine initial manual review requirement
    needs_manual_review = 1 if file_type in ['png', 'jpg', 'jpeg', 'bmp', 'tiff'] else 0

    doc_data = {
        "project_id": project_id,
        "file_name": saved_file_name,
        "file_version": file_version,
        "original_name": file_name,
        "file_type": file_type,
        "file_size_bytes": file_size,
        "sha256_hash": sha256_hash,
        "ingestion_timestamp": ingestion_ts,
        "extracted_text": "",
        "ocr_engine_used": "Pending",
        "doc_date": "",
        "summary": "",
        "tags": custom_tags,
        "compliance_category": custom_category if custom_category else "General Legal / Audit",
        "chain_of_custody_status": "VERIFIED",
        "file_path": file_path,
        "manual_description": "",
        "needs_manual_review": needs_manual_review
    }

    doc_id = database.insert_document(doc_data)
    doc_data["id"] = doc_id

    # Automatically trigger extraction & email itemization
    import extraction
    import nlp_tagger
    text, engine_used = extraction.extract_text_from_file(file_path, file_type)
    nlp_res = nlp_tagger.analyze_document_content(text, saved_file_name)

    quality = extraction.evaluate_text_quality(text)
    if not quality["is_sufficient"] or "UNREADABLE" in engine_used or file_type in ['png', 'jpg', 'jpeg', 'bmp', 'tiff']:
        needs_manual_review = 1

    updates = {
        "extracted_text": text,
        "ocr_engine_used": engine_used,
        "doc_date": nlp_res["primary_date"],
        "summary": nlp_res["summary"],
        "tags": custom_tags if custom_tags else nlp_res["tags"],
        "compliance_category": custom_category if custom_category else nlp_res["compliance_category"],
        "needs_manual_review": needs_manual_review
    }
    database.update_document(doc_id, updates)
    doc_data.update(updates)

    # Itemize emails / communications if applicable
    if file_type in ['eml', 'msg'] or "From:" in text or "Von:" in text:
        turns = extraction.itemization_email_communications(file_path, file_type, text)
        database.delete_communications_for_doc(doc_id)
        for t in turns:
            t["project_id"] = project_id
            t["parent_doc_id"] = doc_id
            t["sha256_hash"] = sha256_hash
            database.insert_communication(t)

    return doc_data, True

def replace_document_file(
    doc_id: int, 
    file_name: str, 
    file_bytes: bytes, 
    custom_tags: str = "", 
    custom_category: str = ""
) -> Dict[str, Any]:
    """Replaces a specific document's physical file with a re-uploaded version, updates SHA-256 hash, and re-runs text extraction & reconciliation."""
    doc = database.get_document_by_id(doc_id)
    if not doc:
        raise ValueError(f"Document ID #{doc_id} not found.")

    project_id = doc.get("project_id", 1)
    project_dir = ensure_project_storage_dir(project_id)

    sha256_hash = compute_sha256(file_bytes)
    file_size = len(file_bytes)

    base_name, ext = os.path.splitext(file_name)
    file_type = ext.lstrip('.').lower() if ext else doc["file_type"]

    # Calculate version increment
    curr_v = doc.get("file_version", "v1")
    v_num = 2
    if curr_v.startswith("v") and curr_v[1:].isdigit():
        v_num = int(curr_v[1:]) + 1
    new_version = f"v{v_num}"

    saved_file_name = f"{base_name}-v{v_num}{ext}" if v_num > 1 else file_name
    file_path = os.path.join(project_dir, saved_file_name)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    # Re-run text extraction & OCR
    import extraction
    import nlp_tagger
    text, engine_used = extraction.extract_text_from_file(file_path, file_type)
    nlp_res = nlp_tagger.analyze_document_content(text, saved_file_name)

    final_category = custom_category if custom_category else (doc.get("compliance_category") or nlp_res["compliance_category"])
    final_tags = custom_tags if custom_tags else (doc.get("tags") or nlp_res["tags"])

    quality = extraction.evaluate_text_quality(text)
    needs_review = 1 if (not quality["is_sufficient"] or "UNREADABLE" in engine_used or file_type in ['png', 'jpg', 'jpeg', 'bmp', 'tiff']) else 0

    updates = {
        "file_name": saved_file_name,
        "file_version": new_version,
        "file_type": file_type,
        "file_size_bytes": file_size,
        "sha256_hash": sha256_hash,
        "file_path": file_path,
        "extracted_text": text,
        "ocr_engine_used": engine_used,
        "doc_date": nlp_res["primary_date"] or doc.get("doc_date", ""),
        "summary": nlp_res["summary"],
        "tags": final_tags,
        "compliance_category": final_category,
        "chain_of_custody_status": "VERIFIED_REUPLOADED",
        "needs_manual_review": needs_review
    }

    database.update_document(doc_id, updates)

    # Re-itemize email communications
    if file_type in ['eml', 'msg'] or "From:" in text or "Von:" in text:
        turns = extraction.itemization_email_communications(file_path, file_type, text)
        database.delete_communications_for_doc(doc_id)
        for t in turns:
            t["project_id"] = project_id
            t["parent_doc_id"] = doc_id
            t["sha256_hash"] = sha256_hash
            database.insert_communication(t)

    return database.get_document_by_id(doc_id)
