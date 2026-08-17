import database
import ingestion
import extraction
import nlp_tagger
import reconciliation
import pdf_report
import sample_data
import os

print("--- Step 1: Initializing DB & Creating Workspace ---")
database.init_db()
proj_id = database.create_project("Pipeline Test Workspace", "Test workspace container.")

print("--- Step 2: Seeding Test Files ---")
sample_files = sample_data.generate_sample_files()
for fname, fbytes in sample_files.items():
    doc_data, is_new = ingestion.process_file_upload(fname, fbytes, project_id=proj_id)

docs = database.get_all_documents(project_id=proj_id)
print(f"Ingested {len(docs)} documents.")
for d in docs:
    print(f"Doc #{d['id']}: {d['file_name']} ({d['file_version']}) | SHA-256: {d['sha256_hash'][:16]}... | Category: {d['compliance_category']}")

print("--- Step 3: Testing File Versioning (-v2) ---")
duplicate_name = "sample_timesheet.csv"
modified_bytes = b"Date,Employee,Hours_Logged,Project,Status\n2026-02-09,User,8.0,Modified Version,Approved\n"
v2_doc, is_new = ingestion.process_file_upload(duplicate_name, modified_bytes, project_id=proj_id)
print(f"Versioned Doc: {v2_doc['file_name']} (Ver: {v2_doc['file_version']}) | Status: {v2_doc['chain_of_custody_status']}")
assert v2_doc['file_version'] == 'v2', "Versioning failed!"

print("--- Step 4: Running Automated Reconciliation Scan ---")
recs = reconciliation.run_automated_reconciliation_scan(project_id=proj_id)
print(f"Flagged {len(recs)} audit reconciliation item(s).")

print("--- Step 5: Generating PDF Audit Report ---")
all_docs = database.get_all_documents(project_id=proj_id)
all_recs = database.get_all_reconciliations(project_id=proj_id)
proj_info = database.get_project_by_id(proj_id)

pdf_bytes = pdf_report.generate_pdf_report(all_docs, all_recs, project_info=proj_info)
print(f"Generated PDF Audit Report ({len(pdf_bytes)} bytes).")
assert len(pdf_bytes) > 500, "PDF generation failed!"

database.delete_project(proj_id)
print("[SUCCESS] PIPELINE TEST COMPLETED SUCCESSFULLY!")
