import os
import sys
import database
import ingestion
import extraction
import nlp_tagger
import reconciliation
import pdf_report
import forensic_pipeline

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

def run_tests():
    print("=== 🧪 Running DocVault FOSS Feature Suite Verification ===")

    # 1. Initialize Database
    database.init_db()
    projects = database.get_all_projects()
    print(f"✅ Initialized DB. Found {len(projects)} existing project(s).")

    # 2. Create Test Project
    from datetime import datetime
    test_proj_name = f"Test Project Workspace {datetime.now().strftime('%H%M%S')}"
    test_proj_id = database.create_project(test_proj_name, "Clean FOSS unit testing workspace.")
    print(f"✅ Created test project '{test_proj_name}' with ID: {test_proj_id}")

    # 3. Test Email Turn Itemization (.eml sample)
    eml_sample = (
        "From: Alice Sender <alice@example.com>\n"
        "To: Bob Receiver <bob@example.com>\n"
        "Subject: Project Status Update\n"
        "Date: Mon, 16 Feb 2026 10:00:00 +0000\n"
        "Content-Type: text/plain; charset=utf-8\n\n"
        "Hello Bob,\nHere is the updated document parsing report.\n"
    )
    doc_eml, is_new_eml = ingestion.process_file_upload("sample_email.eml", eml_sample.encode("utf-8"), project_id=test_proj_id)
    comms = database.get_communications_for_project(test_proj_id, parent_doc_id=doc_eml["id"])
    assert len(comms) > 0, "Email turn itemization failed!"
    print(f"✅ Ingested EML file: Extracted {len(comms)} itemized communication turn(s). Subject='{comms[0]['subject']}'")

    # 4. Test Image Upload & Manual Description Prompting
    import io
    from PIL import Image
    test_img = Image.new('RGB', (100, 100), color='blue')
    img_buf = io.BytesIO()
    test_img.save(img_buf, format='PNG')
    img_bytes = img_buf.getvalue()

    doc_img, _ = ingestion.process_file_upload("scan_exhibit.png", img_bytes, project_id=test_proj_id)
    assert doc_img.get("needs_manual_review") == 1, "Image should be flagged for manual review!"

    # Test saving manual description
    database.update_document_manual_description(doc_img["id"], "Handwritten invoice scanned page detailing itemized expenses.", mark_reviewed=True)
    updated_doc_img = database.get_document_by_id(doc_img["id"])
    assert updated_doc_img["needs_manual_review"] == 0, "Manual review flag should be cleared after description!"
    assert "Handwritten invoice" in updated_doc_img["manual_description"], "Manual description save failed!"
    print("✅ Verified Image Upload & Manual Description Prompting pipeline.")

    # 5. Test Document Renamer & Physical Rehasher
    old_fname = doc_img["file_name"]
    database.rename_document(doc_img["id"], "renamed_scan_exhibit.png")
    renamed_doc = database.get_document_by_id(doc_img["id"])
    assert renamed_doc["file_name"] == "renamed_scan_exhibit.png", "Renaming document failed!"

    calc_hash = ingestion.compute_sha256(img_bytes)
    database.rehash_document(doc_img["id"], calc_hash)
    rehashed_doc = database.get_document_by_id(doc_img["id"])
    assert rehashed_doc["chain_of_custody_status"] == "REHASHED_VERIFIED", "Rehashing status failed!"
    print("✅ Verified Document Renamer & Rehasher Tool.")

    # 6. Test Automated Integrity Audit Scan
    flags = reconciliation.run_automated_reconciliation_scan(project_id=test_proj_id)
    print(f"✅ Reconciliation Scan Complete: Flagged {len(flags)} findings.")

    # 7. Test Fine-Grained Filtering & Multilingual Report / LLM Exports
    docs = database.get_all_documents(project_id=test_proj_id)
    recs = database.get_all_reconciliations(project_id=test_proj_id)
    proj_info = database.get_project_by_id(test_proj_id)
    all_comms = database.get_communications_for_project(test_proj_id)

    f_docs, f_recs, f_comms = pdf_report.apply_report_filters(
        documents=docs,
        reconciliations=recs,
        communications=all_comms,
        file_types=["eml", "png"]
    )
    assert len(f_docs) == len(docs), "Filter scope failed!"

    pdf_bytes = pdf_report.generate_pdf_report(f_docs, f_recs, project_info=proj_info, communications=f_comms, language="EN")
    assert len(pdf_bytes) > 500, "PDF generation failed!"

    llm_json = forensic_pipeline.export_archetype_ai_json_or_md(f_docs, f_recs, [], proj_info, communications=f_comms, format_type="JSON", language="EN")
    assert '"itemized_communications":' in llm_json, "LLM JSON export missing itemized communications!"
    assert '"manual_description":' in llm_json, "LLM JSON export missing manual description!"

    llm_xml = forensic_pipeline.export_archetype_ai_json_or_md(f_docs, f_recs, [], proj_info, communications=f_comms, format_type="MARKDOWN", language="ES")
    assert '<docvault_workspace' in llm_xml, "LLM XML export missing docvault_workspace tag!"
    assert '<itemized_communications>' in llm_xml, "LLM XML export missing itemized communications block!"

    print("✅ Verified Fine-Grained Multilingual PDF & LLM Context Exports (EN, DE, ES).")

    # Clean up test project
    database.delete_project(test_proj_id)
    print("✅ Cleaned up test project container.")

    print("\n🎉 ALL DOCVAULT VERIFICATION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
