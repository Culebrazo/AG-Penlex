import streamlit as st
import pandas as pd
import os
import json
import importlib
from datetime import datetime
from PIL import Image

import database
import ingestion
import extraction
import nlp_tagger
import reconciliation
import pdf_report
import forensic_pipeline
import i18n

# Force Streamlit to reload custom module definitions on code changes
importlib.reload(database)
importlib.reload(ingestion)
importlib.reload(extraction)
importlib.reload(nlp_tagger)
importlib.reload(reconciliation)
importlib.reload(pdf_report)
importlib.reload(forensic_pipeline)
importlib.reload(i18n)

# Page Config
st.set_page_config(
    page_title="DocVault — Document Forensic & Analysis Tool",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Initialize DB Schema
database.init_db()

# Session State Initialization for Languages
if "ui_lang" not in st.session_state:
    st.session_state.ui_lang = "EN"
if "report_lang" not in st.session_state:
    st.session_state.report_lang = "EN"

def get_txt(key: str, **kwargs) -> str:
    return i18n.get_text(key, st.session_state.ui_lang, **kwargs)

# Custom Dark Slate Styling
DARK_SLATE_CSS = """
<style>
    .main-header {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        padding: 18px 24px;
        border-radius: 12px;
        color: #F8FAFC;
        margin-bottom: 20px;
        border: 1px solid #334155;
        box-shadow: 0 8px 16px -2px rgba(0, 0, 0, 0.3);
    }
    .main-title {
        font-size: 24px;
        font-weight: 700;
        letter-spacing: -0.5px;
        color: #38BDF8;
    }
    .main-subtitle {
        font-size: 13px;
        color: #94A3B8;
        margin-top: 4px;
    }
    .metric-card {
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 14px 18px;
        text-align: center;
    }
</style>
"""
st.markdown(DARK_SLATE_CSS, unsafe_allow_html=True)

# Fetch all active projects
projects = database.get_all_projects()

# ==============================================================================
# ZERO PROJECTS ONBOARDING VIEW
# ==============================================================================
if not projects:
    st.markdown(f"""
    <div class="main-header">
        <div class="main-title">{get_txt('app_title')}</div>
        <div class="main-subtitle">Open-Source Document Ingestion, Parsing & Analysis Tool</div>
    </div>
    """, unsafe_allow_html=True)

    col_ob1, col_ob2, col_ob3 = st.columns([1, 2, 1])
    with col_ob2:
        st.info(get_txt("no_projects_warning"))
        with st.form("create_first_project_form"):
            st.markdown("### ➕ Create Your First Project Workspace")
            p_name = st.text_input("Project Name:", placeholder="e.g. Audit Investigation 2026")
            p_desc = st.text_area("Project Description:", placeholder="Brief overview of documents to be analyzed...")
            if st.form_submit_button("🚀 Create Project Workspace", type="primary", use_container_width=True):
                if p_name.strip():
                    new_id = database.create_project(p_name, p_desc)
                    st.session_state.active_project_id = new_id
                    database.set_last_opened_project_id(new_id)
                    st.success(f"Created project '{p_name}'!")
                    st.rerun()
                else:
                    st.warning("Please enter a valid project name.")
    st.stop()

# --- Active Project Workspace Selection ---
if "active_project_id" not in st.session_state:
    st.session_state.active_project_id = database.get_last_opened_project_id()

valid_pids = [p['id'] for p in projects]
if st.session_state.active_project_id not in valid_pids:
    st.session_state.active_project_id = valid_pids[0]

active_proj_info = database.get_project_by_id(st.session_state.active_project_id)
database.set_last_opened_project_id(st.session_state.active_project_id)

# Helper function to jump to specific document viewer
def jump_to_document_viewer(doc_id: int):
    st.session_state.selected_doc_id = doc_id
    st.rerun()

def render_clickable_doc(doc_identifier, key_prefix: str, label_suffix: str = ""):
    doc_item = None
    if isinstance(doc_identifier, int):
        doc_item = database.get_document_by_id(doc_identifier)
    elif isinstance(doc_identifier, str):
        docs = database.get_all_documents(project_id=st.session_state.active_project_id)
        for d in docs:
            if d["file_name"].lower() == doc_identifier.lower() or doc_identifier.lower() in d["file_name"].lower():
                doc_item = d
                break

    if doc_item:
        btn_label = f"📄 {doc_item['file_name']}" + (f" ({label_suffix})" if label_suffix else "")
        if st.button(btn_label, key=f"link_{key_prefix}_{doc_item['id']}", use_container_width=False):
            jump_to_document_viewer(doc_item['id'])
    else:
        st.write(f"📄 `{doc_identifier}`")

# ==============================================================================
# TOP WORKSPACE HEADER & CONTROL BAR
# ==============================================================================
col_hdr_left, col_hdr_right = st.columns([3, 2])

with col_hdr_left:
    st.markdown(f"""
    <div class="main-header">
        <div class="main-title">{get_txt('app_title')}</div>
        <div class="main-subtitle">{get_txt('active_workspace')}: <strong>{active_proj_info['name']}</strong> | {get_txt('storage')}: <code>{active_proj_info['storage_dir']}</code></div>
    </div>
    """, unsafe_allow_html=True)

    col_l1, col_l2 = st.columns(2)
    with col_l1:
        ui_lang_sel = st.selectbox(
            get_txt("ui_lang"),
            options=["🇬🇧 English (EN)", "🇩🇪 Deutsch (DE)", "🇪🇸 Español (ES)"],
            index=0 if st.session_state.ui_lang == "EN" else (1 if st.session_state.ui_lang == "DE" else 2),
            key="ui_lang_sel_widget"
        )
        new_ui_lang = "EN" if "EN" in ui_lang_sel else ("DE" if "DE" in ui_lang_sel else "ES")
        if new_ui_lang != st.session_state.ui_lang:
            st.session_state.ui_lang = new_ui_lang
            st.rerun()

    with col_l2:
        rep_lang_sel = st.selectbox(
            get_txt("report_lang"),
            options=["🇬🇧 English (EN)", "🇩🇪 Deutsch (DE)", "🇪🇸 Español (ES)"],
            index=0 if st.session_state.report_lang == "EN" else (1 if st.session_state.report_lang == "DE" else 2),
            key="rep_lang_sel_widget"
        )
        st.session_state.report_lang = "EN" if "EN" in rep_lang_sel else ("DE" if "DE" in rep_lang_sel else "ES")

with col_hdr_right:
    proj_map = {f"📁 {p['name']} (#PRJ-{p['id']})": p['id'] for p in projects}
    active_idx = 0
    for idx, (label, pid) in enumerate(proj_map.items()):
        if pid == st.session_state.active_project_id:
            active_idx = idx
            break

    sel_proj_label = st.selectbox(
        get_txt("switch_workspace"),
        options=list(proj_map.keys()),
        index=active_idx,
        key="top_workspace_selector"
    )
    new_pid = proj_map[sel_proj_label]
    if new_pid != st.session_state.active_project_id:
        st.session_state.active_project_id = new_pid
        database.set_last_opened_project_id(new_pid)
        st.rerun()

    col_w1, col_w2 = st.columns(2)
    with col_w1:
        with st.expander(get_txt("new_workspace")):
            with st.form("new_proj_form_top"):
                np_name = st.text_input(get_txt("case_name"), placeholder="e.g. Contract Audit 2026")
                np_desc = st.text_area(get_txt("case_notes"), placeholder="Scope notes...")
                if st.form_submit_button(get_txt("create_workspace"), type="primary", use_container_width=True):
                    if np_name.strip():
                        n_id = database.create_project(np_name, np_desc)
                        st.session_state.active_project_id = n_id
                        database.set_last_opened_project_id(n_id)
                        st.success(f"Created '{np_name}'!")
                        st.rerun()
    with col_w2:
        with st.expander(get_txt("settings_purge")):
            st.caption(f"Storage path: `{os.path.abspath(active_proj_info['storage_dir'])}`")
            if st.button(get_txt("reset_app"), type="secondary", use_container_width=True):
                database.reset_database_and_storage()
                st.session_state.active_project_id = 1
                st.success("App purged! Clean state re-initialized.")
                st.rerun()

# Fetch Active Workspace Records
docs = database.get_all_documents(project_id=st.session_state.active_project_id)
comms = database.get_communications_for_project(project_id=st.session_state.active_project_id)
recs = database.get_all_reconciliations(project_id=st.session_state.active_project_id)
cnotes = database.get_all_case_notes(project_id=st.session_state.active_project_id)

# Metrics Bar
total_bytes = sum(d.get("file_size_bytes", 0) for d in docs)
size_mb = total_bytes / (1024 * 1024)
high_flags = sum(1 for r in recs if r.get("severity") == "HIGH" and r.get("status") == "FLAGGED")
pending_reviews = sum(1 for d in docs if d.get("needs_manual_review", 0) == 1)

col_m1, col_m2, col_m3, col_m4 = st.columns(4)
with col_m1:
    st.metric(get_txt("metrics_docs"), f"{len(docs)} files", f"{size_mb:.1f} MB")
with col_m2:
    st.metric(get_txt("metrics_comms"), f"{len(comms)} turns", "Itemized")
with col_m3:
    st.metric(get_txt("metrics_flags"), f"{len(recs)} findings", f"{high_flags} HIGH")
with col_m4:
    st.metric(get_txt("metrics_review"), f"{pending_reviews} pending", "Manual OCR / Scan")

st.divider()

# Main Application Tabs
tab_ingest, tab_inspect, tab_ledger, tab_audit, tab_export = st.tabs([
    get_txt("cluster_1_title"),
    get_txt("cluster_2_title"),
    get_txt("cluster_3_title"),
    get_txt("cluster_4_title"),
    get_txt("cluster_5_title")
])

# ==============================================================================
# TAB 1: INGESTION & ITEMIZATION
# ==============================================================================
with tab_ingest:
    st.markdown(f"### {get_txt('cluster_1_title')}")
    st.caption(get_txt("cluster_1_caption"))

    with st.expander("🏷️ Pre-Assign Tags, Category & Re-upload Settings", expanded=False):
        col_tag1, col_tag2 = st.columns(2)
        with col_tag1:
            custom_category_override = st.selectbox(
                "Pre-Assign Category (Applies to Upload Batch):",
                options=["Auto-Detect via NLP", "Legal / Compliance", "Financial / Accounting", "HR / Timesheet", "Technical / Log", "General"],
                key="ingest_cat_sel"
            )
            custom_category = "" if custom_category_override == "Auto-Detect via NLP" else custom_category_override
        with col_tag2:
            custom_tags_input = st.text_input("Pre-Assign Custom Tags (comma-separated):", placeholder="e.g. exhibit_A, urgent, email_thread", key="ingest_tag_inp")
        
        force_overwrite_flag = st.checkbox("Force Overwrite Duplicate File Hashes", value=False, key="ingest_ovr_chk")

    uploaded_files = st.file_uploader(
        "Drag and drop documents or click to upload:",
        type=["eml", "msg", "pdf", "png", "jpg", "jpeg", "bmp", "tiff", "csv", "xlsx", "docx", "txt", "html", "zip", "tar"],
        accept_multiple_files=True,
        key="main_file_uploader"
    )

    if uploaded_files:
        successful_docs = []
        duplicate_docs = []
        for file in uploaded_files:
            doc_data, is_new = ingestion.process_file_upload(
                file.name,
                file.read(),
                project_id=st.session_state.active_project_id,
                force_overwrite=force_overwrite_flag,
                custom_category=custom_category,
                custom_tags=custom_tags_input
            )
            if is_new:
                successful_docs.append(doc_data)
            else:
                duplicate_docs.append(doc_data)

        if successful_docs:
            st.success(f"✅ Successfully ingested {len(successful_docs)} document(s)!")
            st.rerun()
        if duplicate_docs:
            st.info(f"⚠️ Detected {len(duplicate_docs)} duplicate file(s) with matching SHA-256 hash.")

# ==============================================================================
# TAB 2: DOCUMENT INSPECTOR, RENAMER & MANUAL ANNOTATOR
# ==============================================================================
with tab_inspect:
    st.markdown(f"### {get_txt('cluster_2_title')}")
    st.caption(get_txt("cluster_2_caption"))

    if not docs:
        st.info("No documents found in active project workspace. Upload files in Tab 1.")
    else:
        col_src_box, col_src_cat = st.columns([3, 2])
        with col_src_box:
            search_query = st.text_input("🔍 Search Vault (Filenames, Text, Tags, Hashes):", placeholder="Type search terms...", key="vault_search_box")
        with col_src_cat:
            cat_list = ["All Categories"] + sorted(list(set(d["compliance_category"] for d in docs if d.get("compliance_category"))))
            search_cat_filter = st.selectbox("Category Scope:", options=cat_options if 'cat_options' in locals() else cat_list, key="vault_search_cat")

        filtered_docs = docs
        if search_cat_filter != "All Categories":
            filtered_docs = [d for d in filtered_docs if d["compliance_category"] == search_cat_filter]

        if search_query.strip():
            q = search_query.lower().strip()
            filtered_docs = [
                d for d in filtered_docs if
                q in d["file_name"].lower() or
                q in d["extracted_text"].lower() or
                q in d["summary"].lower() or
                q in d["tags"].lower() or
                q in d["sha256_hash"].lower() or
                q in (d.get("manual_description") or "").lower()
            ]

        if filtered_docs:
            doc_map = {f"📄 #{d['id']} | {d['file_name']} (v{d['file_version']}) [{d['compliance_category']}]": d['id'] for d in filtered_docs}
            
            if "selected_doc_id" not in st.session_state or not any(st.session_state.selected_doc_id == d['id'] for d in filtered_docs):
                st.session_state.selected_doc_id = filtered_docs[0]['id']

            curr_idx = 0
            for idx, (label, did) in enumerate(doc_map.items()):
                if did == st.session_state.selected_doc_id:
                    curr_idx = idx
                    break

            selected_doc_label = st.selectbox("Select Active Document to Inspect & Process:", options=list(doc_map.keys()), index=curr_idx, key="active_doc_inspector_sel")
            st.session_state.selected_doc_id = doc_map[selected_doc_label]
            selected_doc = database.get_document_by_id(st.session_state.selected_doc_id)

            if selected_doc:
                # Sub-Tabs inside Inspector
                t_preview, t_manual, t_rename, t_tags = st.tabs([
                    "👁️ Document Viewer & Extracted Text",
                    "🖼️ Image Viewer & Manual Description Prompt",
                    "✏️ Rename & Rehash Tool",
                    "🏷️ Tag & Interlink Notes Manager"
                ])

                # Sub-Tab 1: Preview & Extracted Text
                with t_preview:
                    st.markdown(f"#### Document Envelope: `{selected_doc['file_name']}`")
                    col_p1, col_p2, col_p3 = st.columns(3)
                    with col_p1:
                        st.write(f"• **Doc ID:** #{selected_doc['id']}")
                        st.write(f"• **Version:** `{selected_doc['file_version']}`")
                        st.write(f"• **Category:** `{selected_doc['compliance_category']}`")
                    with col_p2:
                        st.write(f"• **Document Date:** `{selected_doc['doc_date'] or 'Undated'}`")
                        st.write(f"• **Size:** `{selected_doc['file_size_bytes']:,} bytes`")
                        st.write(f"• **OCR Engine:** `{selected_doc['ocr_engine_used']}`")
                    with col_p3:
                        st.write(f"• **SHA-256 Hash:**")
                        st.code(selected_doc['sha256_hash'])

                    st.markdown(f"**Summary:** {selected_doc['summary']}")
                    if selected_doc.get("manual_description"):
                        st.info(f"**Manual Description:** {selected_doc['manual_description']}")

                    st.divider()

                    fpath = selected_doc.get("file_path", "")
                    ftype = selected_doc.get("file_type", "").lower()

                    if os.path.exists(fpath):
                        if ftype in ["png", "jpg", "jpeg", "bmp", "tiff"]:
                            st.image(fpath, caption=selected_doc['file_name'], use_container_width=True)
                        elif ftype in ["csv", "tsv"]:
                            try:
                                df_p = pd.read_csv(fpath)
                                st.dataframe(df_p, use_container_width=True)
                            except Exception as e:
                                st.warning(f"CSV dataframe preview error: {e}")
                        elif ftype in ["txt", "html", "json", "xml", "eml"]:
                            with open(fpath, "r", encoding="utf-8", errors="ignore") as tf:
                                st.code(tf.read()[:5000], language="text")

                    # Display itemized communications if email
                    doc_comms = database.get_communications_for_project(parent_doc_id=selected_doc['id'])
                    if doc_comms:
                        st.markdown(f"##### ✉️ Itemized Communications ({len(doc_comms)} turns extracted)")
                        for c in doc_comms:
                            st.markdown(f"• **From:** `{c['sender']}` ➡️ **To:** `{c['recipients']}` | **Date:** `{c['timestamp']}`")
                            st.markdown(f"  **Subject:** {c['subject']}")
                            st.text_area(f"Turn Content #{c['id']}:", value=c['content'], height=100, key=f"comm_view_{c['id']}")
                            st.divider()

                    anchored_text = nlp_tagger.format_text_with_sentence_anchors(selected_doc['extracted_text'], selected_doc['id'], selected_doc['file_name'])
                    st.text_area("Extracted Text Corpus with Sentence Anchors:", value=anchored_text, height=300)

                # Sub-Tab 2: Image Viewer & Manual Description Prompt
                with t_manual:
                    st.markdown(f"#### 🖼️ Image Viewer & Manual Content Annotation")
                    if selected_doc.get("needs_manual_review", 0) == 1:
                        st.warning(get_txt("manual_review_prompt"))

                    col_img_v, col_img_desc = st.columns([1, 1])

                    with col_img_v:
                        fpath = selected_doc.get("file_path", "")
                        ftype = selected_doc.get("file_type", "").lower()
                        if os.path.exists(fpath) and ftype in ["png", "jpg", "jpeg", "bmp", "tiff"]:
                            st.image(fpath, caption=selected_doc['file_name'], use_container_width=True)
                        else:
                            st.info(f"File format (.{ftype}) preview or scan view.")

                    with col_img_desc:
                        st.markdown("##### Describe Image / Unreadable Scan Content")
                        curr_desc = selected_doc.get("manual_description", "")
                        new_desc = st.text_area(
                            "Enter machine-readable description, transcript, or exhibit notes:",
                            value=curr_desc,
                            height=250,
                            key=f"manual_desc_area_{selected_doc['id']}"
                        )
                        if st.button(get_txt("save_manual_desc"), type="primary", key=f"save_mdesc_btn_{selected_doc['id']}"):
                            database.update_document_manual_description(selected_doc['id'], new_desc, mark_reviewed=True)
                            st.success("Saved manual description and marked review complete!")
                            st.rerun()

                # Sub-Tab 3: Renamer & Rehasher
                with t_rename:
                    st.markdown(f"#### ✏️ Document Renamer & SHA-256 Rehasher Tool")

                    col_ren1, col_ren2 = st.columns(2)
                    with col_ren1:
                        st.markdown(f"##### {get_txt('rename_doc_title')}")
                        new_fname = st.text_input("New Filename / Title:", value=selected_doc['file_name'], key=f"rename_inp_{selected_doc['id']}")
                        if st.button("✏️ Apply Rename", key=f"btn_rename_{selected_doc['id']}"):
                            if new_fname.strip():
                                old_path = selected_doc.get("file_path", "")
                                new_path = old_path
                                if old_path and os.path.exists(old_path):
                                    dir_name = os.path.dirname(old_path)
                                    new_path = os.path.join(dir_name, new_fname.strip())
                                    try:
                                        os.rename(old_path, new_path)
                                    except Exception:
                                        new_path = old_path
                                database.rename_document(selected_doc['id'], new_fname.strip(), new_path)
                                st.success(f"Renamed document to '{new_fname.strip()}'!")
                                st.rerun()

                    with col_ren2:
                        st.markdown(f"##### {get_txt('rehash_doc_title')}")
                        st.write(f"Current Recorded SHA-256:")
                        st.code(selected_doc['sha256_hash'])
                        if st.button("🔄 Recalculate File Hash on Disk", key=f"btn_rehash_{selected_doc['id']}"):
                            fpath = selected_doc.get("file_path", "")
                            if os.path.exists(fpath):
                                with open(fpath, "rb") as f:
                                    calc_hash = ingestion.compute_sha256(f.read())
                                database.rehash_document(selected_doc['id'], calc_hash)
                                st.success(f"Recalculated SHA-256: `{calc_hash[:16]}...`!")
                                st.rerun()
                            else:
                                st.error("Physical file not found on disk.")

                # Sub-Tab 4: Tag & Interlink Notes Manager
                with t_tags:
                    st.markdown(f"#### 🏷️ Tags, Compliance Category & Interlinked Notes")
                    with st.form(f"tag_meta_form_{selected_doc['id']}"):
                        u_cat = st.text_input("Category:", value=selected_doc['compliance_category'])
                        u_tags = st.text_input("Tags (comma-separated):", value=selected_doc['tags'])
                        u_date = st.text_input("Document Date Override (YYYY-MM-DD):", value=selected_doc.get('doc_date', ''))
                        if st.form_submit_button("💾 Save Metadata Updates", type="primary"):
                            database.update_document(selected_doc['id'], {
                                "compliance_category": u_cat,
                                "tags": u_tags,
                                "doc_date": u_date
                            })
                            st.success("Metadata updated!")
                            st.rerun()

                    st.divider()
                    st.markdown("##### 💬 Interlinked Case Notes")
                    doc_notes = [n for n in cnotes if n.get("linked_doc_id") == selected_doc['id']]
                    if doc_notes:
                        for n in doc_notes:
                            st.markdown(f"• **[{n['date_ref']}] {n['title']}** ({n['note_type']}) — {n['content']}")
                    else:
                        st.info("No interlinked notes for this document.")

                    with st.form(f"add_note_form_sub_{selected_doc['id']}"):
                        n_title = st.text_input("Note Title:")
                        n_date = st.date_input("Date:", value=datetime.now())
                        n_type = st.selectbox("Note Type:", options=["Statement", "Observation", "Reference", "Note"])
                        n_content = st.text_area("Content:")
                        if st.form_submit_button("Save Interlinked Note", type="primary"):
                            if n_title.strip() and n_content.strip():
                                database.create_case_note(
                                    project_id=st.session_state.active_project_id,
                                    title=n_title,
                                    date_ref=n_date.strftime("%Y-%m-%d"),
                                    note_type=n_type,
                                    content=n_content,
                                    linked_doc_id=selected_doc['id']
                                )
                                st.success("Note saved!")
                                st.rerun()

# ==============================================================================
# TAB 3: CHAIN OF CUSTODY & COMMUNICATIONS LEDGER
# ==============================================================================
with tab_ledger:
    st.markdown(f"### {get_txt('cluster_3_title')}")
    st.caption(get_txt("cluster_3_caption"))

    if docs:
        st.markdown("#### 📦 Cryptographic Document Ledger")
        for d in docs:
            col_l1, col_l2, col_l3, col_l4 = st.columns([3, 2, 3, 2])
            with col_l1:
                render_clickable_doc(d['id'], "custody_ledger_tab")
            with col_l2:
                st.caption(d['compliance_category'])
            with col_l3:
                st.code(d['sha256_hash'])
            with col_l4:
                st.caption(f"{d['doc_date'] or '[Undated]'}")
            st.divider()

    if comms:
        st.markdown("#### ✉️ Itemized Communications Ledger")
        for c in comms:
            st.markdown(f"• **[{c.get('timestamp', 'Undated')}] {c.get('subject', 'No Subject')}** | Sender: `{c.get('sender', 'Unknown')}` ➡️ Recipients: `{c.get('recipients', '')}`")
            st.caption(f"Parent Document #{c['parent_doc_id']} | Hash: `{c.get('sha256_hash', '')[:12]}...`")
            st.text_area(f"Comm Turn #{c['id']}:", value=c.get('content', ''), height=70, key=f"comm_ledger_view_{c['id']}")
            st.divider()

# ==============================================================================
# TAB 4: DATA INTEGRITY & DISCREPANCY AUDIT
# ==============================================================================
with tab_audit:
    st.markdown(f"### {get_txt('cluster_4_title')}")
    st.caption(get_txt("cluster_4_caption"))

    col_btn_scan, col_btn_purge = st.columns([2, 2])
    with col_btn_scan:
        if st.button(get_txt("btn_run_scan"), type="primary", use_container_width=True):
            new_flags = reconciliation.run_automated_reconciliation_scan(project_id=st.session_state.active_project_id)
            st.success(f"Audit scan complete: Processed {len(new_flags)} items!")
            st.rerun()
    with col_btn_purge:
        if st.button(get_txt("btn_purge_fp"), use_container_width=True):
            purged = database.purge_false_positive_missing_ref_flags(project_id=st.session_state.active_project_id)
            st.success(f"Purged {purged} false positive reference flags!")
            st.rerun()

    if not recs:
        st.success(f"No integrity anomalies flagged. Click 'Run Audit Scan' above to scan vault.")
    else:
        from collections import defaultdict
        grouped_recs = defaultdict(list)
        for r in recs:
            grouped_recs[r["discrepancy_type"]].append(r)

        st.markdown(f"**Found {len(recs)} total finding(s) across {len(grouped_recs)} audit rule category/categories:**")

        for disc_type, items in grouped_recs.items():
            high_cnt = sum(1 for item in items if item["severity"] == "HIGH" and item["status"] == "FLAGGED")
            unresolved_cnt = sum(1 for item in items if item["status"] == "FLAGGED")
            badge_color = "🔴" if high_cnt > 0 else ("🟡" if unresolved_cnt > 0 else "🟢")
            
            with st.expander(f"{badge_color} {disc_type} ({len(items)} finding(s) — {unresolved_cnt} active)", expanded=True):
                for idx, r in enumerate(items):
                    status_badge = "🔴 FLAGGED" if r["status"] == "FLAGGED" else ("🟢 RESOLVED" if r["status"] == "RESOLVED" else "🟡 EXPLAINED")
                    st.markdown(f"**{status_badge}** | Date: `{r['date_ref']}` | Severity: **{r['severity']}**")
                    
                    col_e1, col_e2 = st.columns(2)
                    with col_e1:
                        render_clickable_doc(r['source_file_1'], f"audit_s1_{idx}", label_suffix="Source 1")
                        st.write(f"• {r['detail_1']}")
                    with col_e2:
                        render_clickable_doc(r['source_file_2'], f"audit_s2_{idx}", label_suffix="Source 2")
                        st.write(f"• {r['detail_2']}")

                    if r.get("notes"):
                        st.caption(f"Notes: {r['notes']}")

                    col_act1, col_act2, col_act3 = st.columns(3)
                    with col_act1:
                        if st.button("🟢 Mark RESOLVED", key=f"res_audit_{r['id']}"):
                            database.update_reconciliation_status(r['id'], "RESOLVED", "Confirmed resolved.")
                            st.rerun()
                    with col_act2:
                        if st.button("🟡 Mark EXPLAINED", key=f"exp_audit_{r['id']}"):
                            database.update_reconciliation_status(r['id'], "EXPLAINED", "Documented explanation.")
                            st.rerun()
                    with col_act3:
                        if st.button("🔴 Re-Flag", key=f"flag_audit_{r['id']}"):
                            database.update_reconciliation_status(r['id'], "FLAGGED")
                            st.rerun()
                    st.divider()

# ==============================================================================
# TAB 5: FINE-TUNED MULTILINGUAL EXPORT & LLM CONTEXT GENERATOR
# ==============================================================================
with tab_export:
    st.markdown(f"### {get_txt('cluster_5_title')}")
    st.caption(get_txt("cluster_5_caption"))

    with st.expander("🎯 Fine-Tuned Export Filter Controls & Output Options", expanded=True):
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            st.markdown("##### 📅 Date Range Filter")
            filter_start_date = st.text_input("Start Date (YYYY-MM-DD):", placeholder="e.g. 2026-01-01", key="export_f_sdate")
            filter_end_date = st.text_input("End Date (YYYY-MM-DD):", placeholder="e.g. 2026-12-31", key="export_f_edate")
        
        with col_f2:
            st.markdown("##### 📁 File Type Scope Filter")
            ft_email = st.checkbox("Emails (.eml, .msg)", value=True, key="chk_ft_email")
            ft_image = st.checkbox("Images / Scans / Screenshots", value=True, key="chk_ft_img")
            ft_pdf = st.checkbox("PDF Documents", value=True, key="chk_ft_pdf")
            ft_data = st.checkbox("Spreadsheets & Text Files", value=True, key="chk_ft_data")
        
        with col_f3:
            st.markdown("##### ⚙️ Audit & Review Status Filter")
            status_scope = st.radio("Status Filter Scope:", options=["All Items", "Verified Only", "Needs Manual Review Only"], key="exp_status_radio")
            export_lang = st.selectbox(get_txt("report_lang"), options=["🇬🇧 English (EN)", "🇩🇪 Deutsch (DE)", "🇪🇸 Español (ES)"], index=0 if st.session_state.report_lang == "EN" else (1 if st.session_state.report_lang == "DE" else 2), key="exp_lang_sel_tab5")
            selected_exp_lang = "EN" if "EN" in export_lang else ("DE" if "DE" in export_lang else "ES")

        st.divider()

        # Build list of active selected file extension filters
        active_ft_list = []
        if ft_email:
            active_ft_list.extend(["eml", "msg"])
        if ft_image:
            active_ft_list.extend(["png", "jpg", "jpeg", "bmp", "tiff"])
        if ft_pdf:
            active_ft_list.append("pdf")
        if ft_data:
            active_ft_list.extend(["csv", "xlsx", "xls", "docx", "txt", "html"])

        status_code = "ALL" if "All" in status_scope else ("VERIFIED" if "Verified" in status_scope else "NEEDS_REVIEW")

        # Apply fine-grained filtering
        filtered_export_docs, filtered_export_recs, filtered_export_comms = pdf_report.apply_report_filters(
            documents=docs,
            reconciliations=recs,
            communications=comms,
            start_date=filter_start_date.strip(),
            end_date=filter_end_date.strip(),
            file_types=active_ft_list,
            review_status=status_code
        )

        st.info(f"📊 **Filtered Package Scope:** {len(filtered_export_docs)} document(s), {len(filtered_export_comms)} communication(s), and {len(filtered_export_recs)} audit flag(s) included.")

        st.divider()

        export_target = st.radio(
            "Select Output Archetype:",
            options=[
                get_txt("arch_a"),
                get_txt("arch_b"),
                get_txt("arch_c")
            ],
            key="export_target_archetype_radio"
        )

        st.divider()

        safe_proj_filename = "".join(c for c in active_proj_info['name'] if c.isalnum() or c in (' ', '_')).rstrip().replace(' ', '_')

        if "Human Briefing" in export_target or "PDF" in export_target:
            st.markdown("##### 🏛️ Human-Readable PDF Audit Report")
            st.caption("Generates a formal A4 PDF report with document ledger, itemized communications, manual image descriptions, and audit findings.")
            if filtered_export_docs:
                if st.button(get_txt("btn_gen_package") + " (PDF)", type="primary", use_container_width=True, key="btn_gen_pdf_final"):
                    pdf_bytes = pdf_report.generate_pdf_report(
                        documents=filtered_export_docs,
                        reconciliations=filtered_export_recs,
                        project_info=active_proj_info,
                        communications=filtered_export_comms,
                        language=selected_exp_lang
                    )
                    st.session_state.final_pdf_bytes = pdf_bytes

                if "final_pdf_bytes" in st.session_state:
                    st.download_button(
                        label=get_txt("btn_download") + " (.pdf)",
                        data=st.session_state.final_pdf_bytes,
                        file_name=f"DocVault_Audit_Report_{safe_proj_filename}_{selected_exp_lang}_{datetime.now().strftime('%Y%m%d')}.pdf",
                        mime="application/pdf",
                        use_container_width=True
                    )
            else:
                st.warning("No documents match current filter criteria.")

        elif "LLM Long-Context" in export_target or "RAG" in export_target:
            st.markdown("##### 🤖 LLM Long-Context Prompt Export")
            st.caption("Generates machine-dense structured prompt context (JSON or XML-tagged Markdown with line anchors and itemized communications) optimized for RAG / LLM context windows.")
            
            ai_fmt = st.radio("AI Output Format:", options=["XML-Tagged Flat Markdown (.md)", "JSON Dataset Object (.json)"], horizontal=True, key="ai_fmt_rad_tab5")
            fmt_type = "MARKDOWN" if "Markdown" in ai_fmt else "JSON"

            if filtered_export_docs:
                if st.button(get_txt("btn_gen_package") + " (LLM)", type="primary", use_container_width=True, key="btn_gen_llm_final"):
                    llm_str = forensic_pipeline.export_archetype_ai_json_or_md(
                        documents=filtered_export_docs,
                        reconciliations=filtered_export_recs,
                        case_notes=cnotes,
                        project_info=active_proj_info,
                        communications=filtered_export_comms,
                        format_type=fmt_type,
                        language=selected_exp_lang
                    )
                    st.session_state.final_llm_str = llm_str

                if "final_llm_str" in st.session_state:
                    ext_str = "md" if fmt_type == "MARKDOWN" else "json"
                    mime_str = "text/markdown" if fmt_type == "MARKDOWN" else "application/json"
                    
                    st.download_button(
                        label=get_txt("btn_download") + f" (.{ext_str})",
                        data=st.session_state.final_llm_str,
                        file_name=f"DocVault_LLM_Context_{safe_proj_filename}_{selected_exp_lang}_{datetime.now().strftime('%Y%m%d')}.{ext_str}",
                        mime=mime_str,
                        use_container_width=True
                    )
                    
                    with st.expander("📋 Preview Generated LLM Context Prompt Window"):
                        st.text_area("LLM Context Output:", value=st.session_state.final_llm_str[:10000], height=350)
            else:
                st.warning("No documents match current filter criteria.")

        else:
            st.markdown("##### 📊 Tabular Data Export")
            st.caption("Export raw CSV dataset of all itemized documents, communications, and audit findings.")
            if filtered_export_docs:
                docs_df = pd.DataFrame(filtered_export_docs)
                comms_df = pd.DataFrame(filtered_export_comms) if filtered_export_comms else pd.DataFrame()
                
                col_d1, col_d2 = st.columns(2)
                with col_d1:
                    st.download_button(
                        label=get_txt("btn_download") + " Document Ledger (.csv)",
                        data=docs_df.to_csv(index=False).encode('utf-8'),
                        file_name=f"DocVault_Documents_{safe_proj_filename}.csv",
                        mime="text/csv",
                        use_container_width=True
                    )
                with col_d2:
                    if not comms_df.empty:
                        st.download_button(
                            label=get_txt("btn_download") + " Itemized Communications (.csv)",
                            data=comms_df.to_csv(index=False).encode('utf-8'),
                            file_name=f"DocVault_Communications_{safe_proj_filename}.csv",
                            mime="text/csv",
                            use_container_width=True
                        )
            else:
                st.warning("No documents match current filter criteria.")
