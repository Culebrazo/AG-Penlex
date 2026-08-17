import sqlite3
import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

DB_PATH = "lexaudit.db"

def get_connection():
    """Establish connection to SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database tables and schema migrations if they do not exist."""
    conn = get_connection()
    cursor = conn.cursor()

    # Projects Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT DEFAULT '',
        storage_dir TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)

    # Documents Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER DEFAULT 1,
        file_name TEXT NOT NULL,
        file_version TEXT NOT NULL DEFAULT 'v1',
        original_name TEXT NOT NULL,
        file_type TEXT NOT NULL,
        file_size_bytes INTEGER NOT NULL,
        sha256_hash TEXT NOT NULL,
        ingestion_timestamp TEXT NOT NULL,
        extracted_text TEXT DEFAULT '',
        ocr_engine_used TEXT DEFAULT 'Direct Text',
        doc_date TEXT DEFAULT '',
        summary TEXT DEFAULT '',
        tags TEXT DEFAULT '',
        compliance_category TEXT DEFAULT 'General',
        chain_of_custody_status TEXT DEFAULT 'VERIFIED',
        file_path TEXT DEFAULT '',
        manual_description TEXT DEFAULT '',
        needs_manual_review INTEGER DEFAULT 0
    )
    """)

    # Communications Table (Itemized emails, turns, and messages)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS communications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        parent_doc_id INTEGER NOT NULL,
        comm_type TEXT DEFAULT 'email_turn',
        timestamp TEXT DEFAULT '',
        sender TEXT DEFAULT '',
        recipients TEXT DEFAULT '',
        subject TEXT DEFAULT '',
        content TEXT DEFAULT '',
        attachment_names TEXT DEFAULT '',
        sha256_hash TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)

    # Audit Reconciliation Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_reconciliation (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER DEFAULT 1,
        discrepancy_type TEXT NOT NULL,
        source_file_1 TEXT NOT NULL,
        source_file_2 TEXT DEFAULT '',
        date_ref TEXT NOT NULL,
        detail_1 TEXT DEFAULT '',
        detail_2 TEXT DEFAULT '',
        severity TEXT DEFAULT 'HIGH',
        status TEXT DEFAULT 'FLAGGED',
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)

    # Case Notes & Verbal Events Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS case_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER DEFAULT 1,
        title TEXT NOT NULL,
        date_ref TEXT NOT NULL,
        note_type TEXT DEFAULT 'Verbal Statement',
        content TEXT NOT NULL,
        linked_doc_id INTEGER DEFAULT NULL,
        created_at TEXT NOT NULL
    )
    """)

    # App Settings Table (Remembers Last Opened Project)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_settings (
        setting_key TEXT PRIMARY KEY,
        setting_value TEXT NOT NULL
    )
    """)

    # Schema Migration Checks
    cursor.execute("PRAGMA table_info(documents)")
    doc_cols = [row["name"] for row in cursor.fetchall()]
    if "project_id" not in doc_cols:
        cursor.execute("ALTER TABLE documents ADD COLUMN project_id INTEGER DEFAULT 1")
    if "manual_description" not in doc_cols:
        cursor.execute("ALTER TABLE documents ADD COLUMN manual_description TEXT DEFAULT ''")
    if "needs_manual_review" not in doc_cols:
        cursor.execute("ALTER TABLE documents ADD COLUMN needs_manual_review INTEGER DEFAULT 0")

    cursor.execute("PRAGMA table_info(audit_reconciliation)")
    rec_cols = [row["name"] for row in cursor.fetchall()]
    if "project_id" not in rec_cols:
        cursor.execute("ALTER TABLE audit_reconciliation ADD COLUMN project_id INTEGER DEFAULT 1")

    cursor.execute("PRAGMA table_info(case_notes)")
    note_cols = [row["name"] for row in cursor.fetchall()]
    if "project_id" not in note_cols:
        cursor.execute("ALTER TABLE case_notes ADD COLUMN project_id INTEGER DEFAULT 1")

    conn.commit()
    conn.close()

# --- Project Management DB Functions ---

def create_project(name: str, description: str = "") -> int:
    """Create a new project workspace."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    
    # Generate storage directory path
    now_str = datetime.now().isoformat()
    cursor.execute("""
    INSERT INTO projects (name, description, storage_dir, created_at)
    VALUES (?, ?, ?, ?)
    """, (name.strip(), description.strip(), "", now_str))
    
    project_id = cursor.lastrowid
    storage_dir = f"storage/projects/project_{project_id}"
    cursor.execute("UPDATE projects SET storage_dir = ? WHERE id = ?", (storage_dir, project_id))
    
    conn.commit()
    conn.close()
    
    # Ensure physical folder exists
    os.makedirs(storage_dir, exist_ok=True)
    return project_id

def get_all_projects() -> List[Dict[str, Any]]:
    """Retrieve list of all active project workspaces."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_project_by_id(project_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve project metadata by ID."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def update_project(project_id: int, updates: Dict[str, Any]):
    """Update project details."""
    conn = get_connection()
    cursor = conn.cursor()
    fields = []
    values = []
    for k, v in updates.items():
        fields.append(f"{k} = ?")
        values.append(v)
    values.append(project_id)
    cursor.execute(f"UPDATE projects SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()

def delete_project(project_id: int):
    """Delete a project and all its associated documents, communications, & reconciliation flags."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM communications WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM documents WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM audit_reconciliation WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM case_notes WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    conn.commit()
    conn.close()

# --- Document DB Functions ---

def insert_document(doc_data: Dict[str, Any]) -> int:
    """Insert a new document record into the database."""
    conn = get_connection()
    cursor = conn.cursor()

    tags_str = doc_data.get("tags", "")
    if isinstance(tags_str, (list, tuple)):
        tags_str = ", ".join(tags_str)

    cursor.execute("""
    INSERT INTO documents (
        project_id, file_name, file_version, original_name, file_type, file_size_bytes,
        sha256_hash, ingestion_timestamp, extracted_text, ocr_engine_used,
        doc_date, summary, tags, compliance_category, chain_of_custody_status, file_path,
        manual_description, needs_manual_review
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc_data.get("project_id", 1),
        doc_data["file_name"],
        doc_data.get("file_version", "v1"),
        doc_data.get("original_name", doc_data["file_name"]),
        doc_data["file_type"],
        doc_data["file_size_bytes"],
        doc_data["sha256_hash"],
        doc_data.get("ingestion_timestamp", datetime.now().isoformat()),
        doc_data.get("extracted_text", ""),
        doc_data.get("ocr_engine_used", "Direct Text"),
        doc_data.get("doc_date", ""),
        doc_data.get("summary", ""),
        tags_str,
        doc_data.get("compliance_category", "General"),
        doc_data.get("chain_of_custody_status", "VERIFIED"),
        doc_data.get("file_path", ""),
        doc_data.get("manual_description", ""),
        doc_data.get("needs_manual_review", 0)
    ))

    doc_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return doc_id

def update_document(doc_id: int, updates: Dict[str, Any]):
    """Update fields of an existing document."""
    conn = get_connection()
    cursor = conn.cursor()

    fields = []
    values = []
    for key, value in updates.items():
        if key == "tags" and isinstance(value, (list, tuple)):
            value = ", ".join(value)
        fields.append(f"{key} = ?")
        values.append(value)

    values.append(doc_id)
    sql = f"UPDATE documents SET {', '.join(fields)} WHERE id = ?"
    cursor.execute(sql, values)
    conn.commit()
    conn.close()

def get_all_documents(project_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Retrieve document records ordered by doc_date / ingestion_timestamp for a given project."""
    conn = get_connection()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("""
        SELECT * FROM documents WHERE project_id = ?
        ORDER BY CASE WHEN doc_date != '' THEN doc_date ELSE ingestion_timestamp END ASC
        """, (project_id,))
    else:
        cursor.execute("""
        SELECT * FROM documents 
        ORDER BY CASE WHEN doc_date != '' THEN doc_date ELSE ingestion_timestamp END ASC
        """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_document_by_id(doc_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single document by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_document_by_hash(sha256_hash: str, project_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Check if a file with the exact SHA-256 hash exists in the project."""
    conn = get_connection()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("SELECT * FROM documents WHERE sha256_hash = ? AND project_id = ?", (sha256_hash, project_id))
    else:
        cursor.execute("SELECT * FROM documents WHERE sha256_hash = ?", (sha256_hash,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_documents_by_original_name(original_name: str, project_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Retrieve all versions of a document by its original filename in the project."""
    conn = get_connection()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("SELECT * FROM documents WHERE original_name = ? AND project_id = ? ORDER BY file_version ASC", (original_name, project_id))
    else:
        cursor.execute("SELECT * FROM documents WHERE original_name = ? ORDER BY file_version ASC", (original_name,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_document(doc_id: int):
    """Delete a document record and its associated itemized communications from database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM communications WHERE parent_doc_id = ?", (doc_id,))
    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()

def update_document_manual_description(doc_id: int, manual_description: str, mark_reviewed: bool = True):
    """Update manual description for a document and optionally clear needs_manual_review flag."""
    conn = get_connection()
    cursor = conn.cursor()
    needs_review = 0 if mark_reviewed else 1
    cursor.execute("""
        UPDATE documents 
        SET manual_description = ?, needs_manual_review = ? 
        WHERE id = ?
    """, (manual_description.strip(), needs_review, doc_id))
    conn.commit()
    conn.close()

def rename_document(doc_id: int, new_file_name: str, new_file_path: str = "") -> bool:
    """Safely rename a document's filename and update file path in database."""
    conn = get_connection()
    cursor = conn.cursor()
    if new_file_path:
        cursor.execute("UPDATE documents SET file_name = ?, file_path = ? WHERE id = ?", (new_file_name.strip(), new_file_path, doc_id))
    else:
        cursor.execute("UPDATE documents SET file_name = ? WHERE id = ?", (new_file_name.strip(), doc_id))
    conn.commit()
    conn.close()
    return True

def rehash_document(doc_id: int, new_sha256_hash: str) -> bool:
    """Update calculated SHA-256 hash for a document."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE documents SET sha256_hash = ?, chain_of_custody_status = 'REHASHED_VERIFIED' WHERE id = ?", (new_sha256_hash, doc_id))
    conn.commit()
    conn.close()
    return True

# --- Itemized Communications DB Functions ---

def insert_communication(comm_data: Dict[str, Any]) -> int:
    """Insert an itemized communication turn/message into the communications table."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO communications (
        project_id, parent_doc_id, comm_type, timestamp, sender, recipients,
        subject, content, attachment_names, sha256_hash, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        comm_data["project_id"],
        comm_data["parent_doc_id"],
        comm_data.get("comm_type", "email_turn"),
        comm_data.get("timestamp", ""),
        comm_data.get("sender", ""),
        comm_data.get("recipients", ""),
        comm_data.get("subject", ""),
        comm_data.get("content", ""),
        comm_data.get("attachment_names", ""),
        comm_data.get("sha256_hash", ""),
        comm_data.get("created_at", datetime.now().isoformat())
    ))
    comm_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return comm_id

def get_communications_for_project(
    project_id: Optional[int] = None, 
    parent_doc_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    """Retrieve itemized communications for a project or specific parent document ordered by timestamp."""
    conn = get_connection()
    cursor = conn.cursor()
    if parent_doc_id is not None:
        cursor.execute("SELECT * FROM communications WHERE parent_doc_id = ? ORDER BY timestamp ASC, id ASC", (parent_doc_id,))
    elif project_id is not None:
        cursor.execute("SELECT * FROM communications WHERE project_id = ? ORDER BY timestamp ASC, id ASC", (project_id,))
    else:
        cursor.execute("SELECT * FROM communications ORDER BY timestamp ASC, id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_communications_for_doc(parent_doc_id: int):
    """Delete all itemized communication turns associated with a parent document."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM communications WHERE parent_doc_id = ?", (parent_doc_id,))
    conn.commit()
    conn.close()

# --- Audit Reconciliation DB Functions ---

def insert_reconciliation_flag(flag_data: Dict[str, Any]) -> int:
    """Insert a new audit reconciliation finding for a project (with automatic deduplication)."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Automatic deduplication check
    cursor.execute("""
        SELECT id FROM audit_reconciliation 
        WHERE project_id = ? AND discrepancy_type = ? AND source_file_1 = ? AND date_ref = ?
    """, (
        flag_data.get("project_id", 1),
        flag_data["discrepancy_type"],
        flag_data["source_file_1"],
        flag_data["date_ref"]
    ))
    existing_row = cursor.fetchone()
    if existing_row:
        conn.close()
        return existing_row[0]

    cursor.execute("""
    INSERT INTO audit_reconciliation (
        project_id, discrepancy_type, source_file_1, source_file_2, date_ref,
        detail_1, detail_2, severity, status, notes, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        flag_data.get("project_id", 1),
        flag_data["discrepancy_type"],
        flag_data["source_file_1"],
        flag_data.get("source_file_2", ""),
        flag_data["date_ref"],
        flag_data.get("detail_1", ""),
        flag_data.get("detail_2", ""),
        flag_data.get("severity", "HIGH"),
        flag_data.get("status", "FLAGGED"),
        flag_data.get("notes", ""),
        flag_data.get("created_at", datetime.now().isoformat())
    ))
    flag_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return flag_id

def purge_duplicate_reconciliation_flags(project_id: Optional[int] = None):
    """Deletes duplicate reconciliation flags keeping only the first record for each unique finding."""
    conn = get_connection()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("""
            DELETE FROM audit_reconciliation 
            WHERE id NOT IN (
                SELECT MIN(id) 
                FROM audit_reconciliation 
                WHERE project_id = ? 
                GROUP BY project_id, discrepancy_type, source_file_1, date_ref
            ) AND project_id = ?
        """, (project_id, project_id))
    else:
        cursor.execute("""
            DELETE FROM audit_reconciliation 
            WHERE id NOT IN (
                SELECT MIN(id) 
                FROM audit_reconciliation 
                GROUP BY project_id, discrepancy_type, source_file_1, date_ref
            )
        """)
    conn.commit()
    conn.close()

def get_all_reconciliations(project_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Fetch audit reconciliation records for a project."""
    conn = get_connection()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("SELECT * FROM audit_reconciliation WHERE project_id = ? ORDER BY date_ref DESC, severity DESC", (project_id,))
    else:
        cursor.execute("SELECT * FROM audit_reconciliation ORDER BY date_ref DESC, severity DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_reconciliation_status(flag_id: int, status: str, notes: str = ""):
    """Update resolution status of a flagged reconciliation item."""
    conn = get_connection()
    cursor = conn.cursor()
    if notes:
        cursor.execute("UPDATE audit_reconciliation SET status = ?, notes = ? WHERE id = ?", (status, notes, flag_id))
    else:
        cursor.execute("UPDATE audit_reconciliation SET status = ? WHERE id = ?", (status, flag_id))
    conn.commit()
    conn.close()

def clear_project_database(project_id: int):
    """Clear all document, communications, and reconciliation records for a specific project."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM communications WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM documents WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM audit_reconciliation WHERE project_id = ?", (project_id,))
    cursor.execute("DELETE FROM case_notes WHERE project_id = ?", (project_id,))
    conn.commit()
    conn.close()

def clear_database():
    """Clear all records from database for fresh session across all projects."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM communications")
    cursor.execute("DELETE FROM documents")
    cursor.execute("DELETE FROM audit_reconciliation")
    cursor.execute("DELETE FROM case_notes")
    conn.commit()
    conn.close()

# --- Case Notes & Interlinking DB Functions ---

def create_case_note(
    project_id: int,
    title: str,
    date_ref: str,
    note_type: str,
    content: str,
    linked_doc_id: Optional[int] = None
) -> int:
    """Create a new case note, verbal statement, or excerpt linked to a document."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO case_notes (project_id, title, date_ref, note_type, content, linked_doc_id, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (project_id, title.strip(), date_ref.strip(), note_type, content.strip(), linked_doc_id, datetime.now().isoformat()))
    note_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return note_id

def get_all_case_notes(project_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Retrieve case notes for a project."""
    conn = get_connection()
    cursor = conn.cursor()
    if project_id is not None:
        cursor.execute("SELECT * FROM case_notes WHERE project_id = ? ORDER BY date_ref DESC, created_at DESC", (project_id,))
    else:
        cursor.execute("SELECT * FROM case_notes ORDER BY date_ref DESC, created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_case_note(note_id: int):
    """Delete a case note by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM case_notes WHERE id = ?", (note_id,))
    conn.commit()
    conn.close()

def reset_database_and_storage():
    """
    Completely purges all projects, documents, communications, reconciliations, and case notes.
    Deletes physical files in storage directories and re-initializes a clean default workspace.
    """
    import shutil
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("DROP TABLE IF EXISTS communications")
    cursor.execute("DROP TABLE IF EXISTS documents")
    cursor.execute("DROP TABLE IF EXISTS audit_reconciliation")
    cursor.execute("DROP TABLE IF EXISTS case_notes")
    cursor.execute("DROP TABLE IF EXISTS projects")
    conn.commit()
    conn.close()

    if os.path.exists("storage"):
        for item in os.listdir("storage"):
            item_path = os.path.join("storage", item)
            if os.path.isdir(item_path) and (item.startswith("project") or item == "projects"):
                try:
                    shutil.rmtree(item_path)
                except Exception:
                    pass

    init_db()

def get_last_opened_project_id() -> int:
    """Retrieve the ID of the last opened project workspace."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT setting_value FROM app_settings WHERE setting_key = 'last_opened_project_id'")
        row = cursor.fetchone()
        conn.close()
        if row and str(row["setting_value"]).isdigit():
            return int(row["setting_value"])
    except Exception:
        conn.close()
    return 1

def set_last_opened_project_id(project_id: int):
    """Save the ID of the last opened project workspace."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
        INSERT INTO app_settings (setting_key, setting_value)
        VALUES ('last_opened_project_id', ?)
        ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
        """, (str(project_id),))
        conn.commit()
    except Exception:
        pass
    conn.close()

def purge_false_positive_missing_ref_flags(project_id: int = 1) -> int:
    """Purges false positive missing reference flags derived from common German word subwords in SQLite."""
    conn = get_connection()
    cursor = conn.cursor()
    
    GERMAN_COMMON_WORDS = [
        "%vertrag%", "%vertrages%", "%vertraglichen%", "%vertragsende%", "%vertraglich%", "%vertrags%",
        "%schreiben%", "%betreff%", "%reff%", "%reffen%", "%doch%", "%jedoch%", "%dokumentiert%",
        "%dokumentierten%", "%dokumentation%", "%dokumente%", "%dokument%", "%file f%", "%referenzennummer%", "%referenznummer%"
    ]
    
    deleted_count = 0
    for pattern in GERMAN_COMMON_WORDS:
        cursor.execute("""
            DELETE FROM audit_reconciliation
            WHERE project_id = ? AND discrepancy_type = 'Referenced File or Annex Missing'
            AND (source_file_2 LIKE ? OR detail_1 LIKE ? OR notes LIKE ?)
        """, (project_id, pattern, pattern, pattern))
        deleted_count += cursor.rowcount

    conn.commit()
    conn.close()
    return deleted_count

