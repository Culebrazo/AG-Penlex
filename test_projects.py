import database
import ingestion
import extraction
import nlp_tagger
import reconciliation
import pdf_report
import sample_data
import os

print("--- Step 1: Initializing DB & Creating Workspace Containers ---")
database.init_db()

proj1_id = database.create_project("Project Alpha Audit", "First project workspace.")
proj2_id = database.create_project("Project Beta Audit", "Second project workspace.")

projects = database.get_all_projects()
print(f"Total Projects in System: {len(projects)}")
for p in projects:
    print(f"  Project #{p['id']}: '{p['name']}' -> Vault Folder: {p['storage_dir']}")

print("\n--- Step 2: Ingesting Files into Project 1 ---")
sample_files = sample_data.generate_sample_files()
for fname, fbytes in sample_files.items():
    doc_data, is_new = ingestion.process_file_upload(fname, fbytes, project_id=proj1_id)

p1_docs = database.get_all_documents(project_id=proj1_id)
print(f"Project #{proj1_id} Document Count: {len(p1_docs)}")
assert len(p1_docs) == 3, "Project 1 should have 3 documents."

print("\n--- Step 3: Ingesting Independent File into Project 2 ---")
p2_doc, is_new2 = ingestion.process_file_upload("agreement.txt", sample_files["agreement.txt"], project_id=proj2_id)

p2_docs = database.get_all_documents(project_id=proj2_id)
print(f"Project #{proj2_id} Document Count: {len(p2_docs)}")
assert len(p2_docs) == 1, "Project 2 should have 1 document."

print("\n--- Step 4: Testing Project-Scoped Reconciliation Scan ---")
recs1 = reconciliation.run_automated_reconciliation_scan(project_id=proj1_id)
recs2 = reconciliation.run_automated_reconciliation_scan(project_id=proj2_id)

print(f"Project #{proj1_id} Reconciliation Flags: {len(recs1)}")
print(f"Project #{proj2_id} Reconciliation Flags: {len(recs2)}")

print("\n--- Step 5: Generating PDF Case Brief for Project 1 ---")
p1_info = database.get_project_by_id(proj1_id)
pdf_bytes1 = pdf_report.generate_pdf_report(p1_docs, recs1, project_info=p1_info)
print(f"Generated PDF Brief for '{p1_info['name']}': {len(pdf_bytes1)} bytes.")
assert len(pdf_bytes1) > 500, "PDF generation failed!"

database.delete_project(proj1_id)
database.delete_project(proj2_id)
print("\n[SUCCESS] MULTI-PROJECT WORKSPACE SEPARATION TESTS PASSED CLEANLY!")
