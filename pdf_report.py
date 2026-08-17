import io
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    """Custom canvas that computes page numbers dynamically (Page X of Y) and adds running header/footer."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        
        # Header (Pages 2+)
        if self._pageNumber > 1:
            self.drawString(54, 800, "CONFIDENTIAL & PRIVILEGED — DOCUMENT AUDIT & ANALYSIS BRIEF")
            self.drawRightString(A4[0] - 54, 800, "DOCVAULT ANALYSIS PIPELINE")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(54, 792, A4[0] - 54, 792)

        # Footer (All Pages)
        page_str = f"Page {self._pageNumber} of {page_count}"
        ts_str = f"Ingestion Audit Stamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
        
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(54, 45, A4[0] - 54, 45)
        
        self.drawString(54, 32, ts_str)
        self.drawRightString(A4[0] - 54, 32, page_str)
        self.restoreState()

def generate_pdf_report(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None,
    communications: Optional[List[Dict[str, Any]]] = None,
    language: str = "EN"
) -> bytes:
    """
    Generates a formal Document Audit PDF report via ReportLab branded for a specific Project.
    Returns bytes of PDF document.
    """
    proj_name = project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace"
    proj_desc = project_info.get("description", "Forensic Document Vault") if project_info else "Forensic Document Vault"
    proj_id = project_info.get("id", 1) if project_info else 1

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=54,
        rightMargin=54,
        topMargin=60,
        bottomMargin=60
    )

    styles = getSampleStyleSheet()
    
    COLOR_PRIMARY = colors.HexColor("#0F172A")    # Dark Slate
    COLOR_ACCENT = colors.HexColor("#10B981")     # Emerald
    COLOR_RED = colors.HexColor("#DC2626")        # Deep Red
    COLOR_TEXT = colors.HexColor("#1E293B")       # Body text
    COLOR_BG_LIGHT = colors.HexColor("#F8FAFC")   # Light gray table fill

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=COLOR_PRIMARY,
        spaceAfter=4
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#475569"),
        spaceAfter=15
    )

    h1_style = ParagraphStyle(
        'SectionH1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=COLOR_PRIMARY,
        spaceBefore=14,
        spaceAfter=8
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=COLOR_TEXT
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.white
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        textColor=COLOR_TEXT
    )

    mono_cell_style = ParagraphStyle(
        'TableCellMono',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#0F172A")
    )

    story = []

    # Title & Header Banner
    story.append(Paragraph(f"FORENSIC JUDICIAL BRIEF: {proj_name.upper()}", title_style))
    story.append(Paragraph(f"Project Description: {proj_desc} | LexAudit Isolation Vault #PRJ-{proj_id}", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=2, color=COLOR_ACCENT, spaceBefore=0, spaceAfter=15))

    # Executive Summary Card
    total_docs = len(documents)
    total_reconciliations = len(reconciliations)
    high_severity_count = sum(1 for r in reconciliations if r.get("severity") == "HIGH")

    summary_box_data = [
        [
            Paragraph("<b>Project Case Title:</b>", body_style), Paragraph(proj_name, body_style),
            Paragraph("<b>Audit Date:</b>", body_style), Paragraph(datetime.now().strftime("%Y-%m-%d"), body_style)
        ],
        [
            Paragraph("<b>Ingested Files:</b>", body_style), Paragraph(f"<b>{total_docs} Document(s)</b>", body_style),
            Paragraph("<b>Flagged Mismatches:</b>", body_style), Paragraph(f"<font color='#DC2626'><b>{total_reconciliations} ({high_severity_count} High Severity)</b></font>", body_style)
        ]
    ]

    summary_table = Table(summary_box_data, colWidths=[120, 120, 120, 120])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), COLOR_BG_LIGHT),
        ('PADDING', (0,0), (-1,-1), 6),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 15))

    # --- SECTION 1: CHAIN OF CUSTODY TABLE ---
    story.append(Paragraph("1. Cryptographic Chain of Custody & Integrity Ledger", h1_style))
    story.append(Paragraph("The following ledger details raw binary file verification within this project vault. SHA-256 hashes establish immutable data lineage.", body_style))
    story.append(Spacer(1, 6))

    custody_data = [
        [
            Paragraph("File Name & Ver", table_header_style),
            Paragraph("SHA-256 Cryptographic Hash", table_header_style),
            Paragraph("Size", table_header_style),
            Paragraph("Ingestion Timestamp", table_header_style),
            Paragraph("Status", table_header_style)
        ]
    ]

    for doc_item in documents:
        fname = f"{doc_item['file_name']} ({doc_item['file_version']})"
        h_str = doc_item['sha256_hash']
        short_hash = f"{h_str[:16]}...{h_str[-16:]}"
        size_kb = f"{doc_item['file_size_bytes'] / 1024:.1f} KB"
        ts = doc_item['ingestion_timestamp'][:19].replace('T', ' ')
        status = doc_item['chain_of_custody_status']

        custody_data.append([
            Paragraph(fname, table_cell_style),
            Paragraph(short_hash, mono_cell_style),
            Paragraph(size_kb, table_cell_style),
            Paragraph(ts, table_cell_style),
            Paragraph(f"<font color='#10B981'><b>{status}</b></font>", table_cell_style)
        ])

    custody_table = Table(custody_data, colWidths=[110, 160, 50, 95, 70])
    custody_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_PRIMARY),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('PADDING', (0,0), (-1,-1), 5),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, COLOR_BG_LIGHT])
    ]))
    story.append(custody_table)
    story.append(Spacer(1, 15))

    # --- SECTION 2: MASTER CHRONOLOGICAL TIMELINE INDEX ---
    story.append(Paragraph("2. Master Chronological Timeline Index", h1_style))
    story.append(Paragraph("Chronologically indexed record of all ingested project documents based on verified document dates and extracted timeline points.", body_style))
    story.append(Spacer(1, 6))

    timeline_data = [
        [
            Paragraph("Doc Date", table_header_style),
            Paragraph("Document Name", table_header_style),
            Paragraph("Category", table_header_style),
            Paragraph("Forensic Summary & Tags", table_header_style),
            Paragraph("Hash Ref", table_header_style)
        ]
    ]

    for doc_item in documents:
        ddate = doc_item['doc_date'] if doc_item['doc_date'] else "[Undated]"
        fname = doc_item['file_name']
        cat = doc_item['compliance_category']
        summary_text = doc_item['summary']
        tags_text = f"<i>Tags: {doc_item['tags']}</i>" if doc_item['tags'] else ""
        combined_desc = f"{summary_text}<br/>{tags_text}" if tags_text else summary_text
        hash_ref = doc_item['sha256_hash'][:8]

        timeline_data.append([
            Paragraph(f"<b>{ddate}</b>", table_cell_style),
            Paragraph(fname, table_cell_style),
            Paragraph(cat, table_cell_style),
            Paragraph(combined_desc, table_cell_style),
            Paragraph(hash_ref, mono_cell_style)
        ])

    timeline_table = Table(timeline_data, colWidths=[65, 95, 95, 175, 55])
    timeline_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_PRIMARY),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('PADDING', (0,0), (-1,-1), 5),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, COLOR_BG_LIGHT])
    ]))
    story.append(timeline_table)
    story.append(Spacer(1, 15))

    # --- SECTION 3: AUDIT FINDINGS & RECONCILIATION REPORT ---
    story.append(Paragraph("3. Data Integrity Audit & Reconciliation Findings", h1_style))
    story.append(Paragraph("Detailed ledger of cross-examined document mismatches, timeline contradictions, and audit anomalies in this project.", body_style))
    story.append(Spacer(1, 6))

    if reconciliations:
        rec_data = [
            [
                Paragraph("Ref Date", table_header_style),
                Paragraph("Discrepancy Type", table_header_style),
                Paragraph("Source Files & Evidence", table_header_style),
                Paragraph("Severity", table_header_style),
                Paragraph("Status", table_header_style)
            ]
        ]

        for r in reconciliations:
            rdate = r['date_ref']
            dtype = r['discrepancy_type']
            sources = f"<b>File 1:</b> {r['source_file_1']}<br/><b>File 2:</b> {r['source_file_2']}"
            evidence = f"• {r['detail_1']}<br/>• {r['detail_2']}"
            if r.get('notes'):
                evidence += f"<br/><i>Note: {r['notes']}</i>"

            sev = r['severity']
            sev_markup = f"<font color='#DC2626'><b>{sev}</b></font>" if sev == "HIGH" else f"<b>{sev}</b>"
            stat = r['status']

            rec_data.append([
                Paragraph(rdate, table_cell_style),
                Paragraph(f"<b>{dtype}</b>", table_cell_style),
                Paragraph(f"{sources}<br/>{evidence}", table_cell_style),
                Paragraph(sev_markup, table_cell_style),
                Paragraph(f"<b>{stat}</b>", table_cell_style)
            ])

        rec_table = Table(rec_data, colWidths=[65, 110, 190, 55, 65])
        rec_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), COLOR_PRIMARY),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('PADDING', (0,0), (-1,-1), 5),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, COLOR_BG_LIGHT])
        ]))
        story.append(rec_table)
    else:
        story.append(Paragraph("<i>No data integrity contradictions or timeline paradoxes detected in current project pool.</i>", body_style))

    story.append(Spacer(1, 20))

    # --- SECTION 4: JUDICIAL CERTIFICATION BLOCK ---
    story.append(KeepTogether([
        HRFlowable(width="100%", thickness=1, color=COLOR_PRIMARY, spaceBefore=10, spaceAfter=10),
        Paragraph("4. Judicial Certification & Forensic Sign-Off", h1_style),
        Paragraph(
            f"I hereby certify under penalty of perjury that the cryptographic SHA-256 hashes, file extraction results, "
            f"and reconciliation findings contained in this brief for <b>{proj_name}</b> were computed directly from raw ingested data streams "
            "without manual alteration of underlying raw document files.",
            body_style
        ),
        Spacer(1, 20),
        Table([
            [
                Paragraph("<b>Auditor Signature:</b> ___________________________", body_style),
                Paragraph("<b>Date:</b> ___________________", body_style)
            ],
            [
                Paragraph("<b>Print Name / Title:</b> Lead GRC Compliance Officer", body_style),
                Paragraph(f"<b>Project Vault Ref:</b> PRJ-{proj_id}-LEXAUDIT", body_style)
            ]
        ], colWidths=[300, 185], style=[('VALIGN', (0,0), (-1,-1), 'MIDDLE')])
    ]))

    # --- SECTION 5: VISUAL IMAGE & SCAN EXHIBITS ---
    from reportlab.platypus import PageBreak, Image as RLImage
    image_docs = [d for d in documents if os.path.exists(d.get("file_path", "")) and d.get("file_type", "").lower() in ["png", "jpg", "jpeg"]]
    
    if image_docs:
        story.append(PageBreak())
        story.append(Paragraph("5. Visual Image & Scan Exhibits", h1_style))
        story.append(Paragraph("Embedded visual evidence sheets for raw image scans, web captures, and screenshot exhibits.", body_style))
        story.append(Spacer(1, 10))

        for idx, d in enumerate(image_docs, start=1):
            story.append(Paragraph(f"<b>Exhibit #{d['id']}: {d['file_name']}</b>", ParagraphStyle('ExTitle', parent=styles['Heading3'], fontSize=11, textColor=COLOR_PRIMARY)))
            story.append(Paragraph(f"<b>SHA-256 Hash:</b> <font fontName='Courier' size='8'>{d['sha256_hash']}</font> | <b>Category:</b> {d['compliance_category']}", body_style))
            story.append(Spacer(1, 6))

            try:
                story.append(RLImage(d['file_path'], width=440, height=220))
                story.append(Spacer(1, 8))
            except Exception:
                pass

            ocr_box_style = ParagraphStyle(
                'OcrBoxStyle',
                parent=styles['Normal'],
                fontName='Courier',
                fontSize=7,
                leading=9,
                textColor=colors.HexColor('#1E293B'),
                backColor=COLOR_BG_LIGHT,
                borderColor=colors.HexColor("#CBD5E1"),
                borderWidth=0.5,
                borderPadding=6,
                spaceBefore=6,
                spaceAfter=12
            )

            ocr_txt = d.get('extracted_text', '[No OCR Text]').strip()
            import re
            ocr_clean = re.sub(r'\n+', '\n', ocr_txt)
            lines_list = ocr_clean.split('\n')[:8]
            ocr_short = "\n".join(lines_list)
            if len(ocr_short) > 400:
                ocr_short = ocr_short[:400] + "..."
            if len(ocr_txt) > len(ocr_short):
                ocr_short += "\n[Transcription truncated for exhibit sheet]"
            
            # Escape XML special characters for ReportLab Paragraph
            safe_ocr_text = ocr_short.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace(chr(10), '<br/>')
            story.append(Paragraph(f"<b>OCR Transcription:</b><br/>{safe_ocr_text}", ocr_box_style))

    doc.build(story, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()

def filter_documents_and_reconciliations(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    filter_category: str = "All Categories",
    high_severity_only: bool = False
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Applies category and severity filters to document and reconciliation lists."""
    filtered_docs = documents
    if filter_category and filter_category != "All Categories":
        filtered_docs = [d for d in documents if d.get("compliance_category") == filter_category]

    filtered_recs = reconciliations
    if high_severity_only:
        filtered_recs = [r for r in reconciliations if r.get("severity") == "HIGH"]

    if filter_category and filter_category != "All Categories":
        allowed_fnames = {d["file_name"] for d in filtered_docs}
        filtered_recs = [r for r in filtered_recs if r.get("source_file_1") in allowed_fnames or r.get("source_file_2") in allowed_fnames]

    return filtered_docs, filtered_recs

def generate_markdown_report(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None,
    target_audience: str = "LEGAL",
    filter_category: str = "All Categories",
    high_severity_only: bool = False
) -> str:
    """Generates targeted Markdown Case Brief (Legal, Layman, or AI format) with optional scope filtering."""
    docs, recs = filter_documents_and_reconciliations(documents, reconciliations, filter_category, high_severity_only)
    proj_name = project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""

    if target_audience == "LAYMAN":
        lines = [
            f"# EXECUTIVE OVERVIEW — {proj_name.upper()}",
            f"**Case Description:** {proj_desc if proj_desc else 'N/A'}",
            f"**Audience Target:** Executive Client / Layman Brief",
            f"**Scope Filter:** Category: `{filter_category}` | High-Severity Only: `{high_severity_only}`",
            f"**Report Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
            "---",
            "## 1. Document Inventory Summary",
            "| File Name | Category | Date | Executive Summary |",
            "| :--- | :--- | :--- | :--- |"
        ]
        for d in docs:
            ddate = d['doc_date'] if d['doc_date'] else "[Undated]"
            lines.append(f"| {d['file_name']} | {d['compliance_category']} | {ddate} | {d['summary']} |")

        lines.extend([
            "\n---",
            "## 2. Key Case Discrepancies & Audit Findings",
            "| Date | Issues Flagged | Files Involved | Plain-English Details | Severity |",
            "| :--- | :--- | :--- | :--- | :--- |"
        ])
        if recs:
            for r in recs:
                lines.append(f"| {r['date_ref']} | {r['discrepancy_type']} | {r['source_file_1']} | {r['detail_1']}; {r['detail_2']} | **{r['severity']}** |")
        else:
            lines.append("| - | No Discrepancies Flagged | - | All document records match expected parameters | - |")

        lines.extend([
            "\n---",
            "## 3. Executive Conclusion",
            f"This summary brief synthesizes **{len(docs)} documents** and **{len(recs)} audit flags** in project vault `{proj_name}`."
        ])
        return "\n".join(lines)

    # Standard Legal / Judicial Format
    lines = [
        f"# JUDICIAL CASE BRIEF — {proj_name.upper()}",
        f"**Project Description:** {proj_desc}",
        f"**Audience Target:** Legal Counsel & Judicial Authority",
        f"**Scope Filter:** Category: `{filter_category}` | High-Severity Only: `{high_severity_only}`",
        f"**Generated by LexAudit GRC Pipeline on:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n",
        "---",
        "## 1. Cryptographic Chain of Custody Table",
        "| File Name | Version | SHA-256 Cryptographic Hash | Size (bytes) | Ingestion Timestamp | Custody Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |"
    ]

    for d in docs:
        lines.append(f"| {d['file_name']} | {d['file_version']} | `{d['sha256_hash']}` | {d['file_size_bytes']} | {d['ingestion_timestamp']} | {d['chain_of_custody_status']} |")

    lines.extend([
        "\n---",
        "## 2. Master Chronological Timeline Index",
        "| Document Date | File Name | Category | Summary | SHA-256 Ref |",
        "| :--- | :--- | :--- | :--- | :--- |"
    ])

    for d in docs:
        ddate = d['doc_date'] if d['doc_date'] else "[Undated]"
        lines.append(f"| {ddate} | {d['file_name']} | {d['compliance_category']} | {d['summary']} | `{d['sha256_hash'][:8]}` |")

    lines.extend([
        "\n---",
        "## 3. Data Integrity Audit & Reconciliation Findings",
        "| Ref Date | Discrepancy Type | Source Files | Evidence Details | Severity | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |"
    ])

    if recs:
        for r in recs:
            lines.append(f"| {r['date_ref']} | {r['discrepancy_type']} | {r['source_file_1']} vs {r['source_file_2']} | {r['detail_1']}; {r['detail_2']} | **{r['severity']}** | {r['status']} |")
    else:
        lines.append("| - | No Discrepancies Flagged | - | - | - | - |")

    lines.extend([
        "\n---",
        "## 4. Forensic Certification",
        f"This document certifies cryptographic chain of custody and forensic reconciliation audit logging for **{proj_name}**.",
        f"\n**Digital Forensic Signature:** `LEXAUDIT-PROJECT-{project_info.get('id', 1) if project_info else 1}-{datetime.now().strftime('%Y%m%d%H%M%S')}`"
    ])

    return "\n".join(lines)

def generate_json_report(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None
) -> str:
    """Generates JSON export of project audit state."""
    import json
    report_obj = {
        "report_metadata": {
            "project_name": project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace",
            "project_description": project_info.get("description", "") if project_info else "",
            "export_timestamp": datetime.now().isoformat(),
            "generator": "LexAudit GRC Pipeline v3.0"
        },
        "summary_statistics": {
            "total_documents": len(documents),
            "total_reconciliations": len(reconciliations),
            "high_severity_count": sum(1 for r in reconciliations if r.get("severity") == "HIGH")
        },
        "documents": documents,
        "reconciliations": reconciliations
    }
    return json.dumps(report_obj, indent=2)

def generate_llm_export_zip(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    case_notes: Optional[List[Dict[str, Any]]] = None,
    project_info: Optional[Dict[str, Any]] = None
) -> bytes:
    """
    Generates a structured, machine-readable ZIP archive for LLM context ingestion & RAG pipelines.
    Includes:
    - 00_PROJECT_MANIFEST.json
    - 01_CHAIN_OF_CUSTODY_INDEX.csv
    - 02_CASE_BRIEF.md
    - 03_INTEGRITY_RECONCILIATION.json
    - 04_CASE_NOTES_INTERLINKED.json
    - extracted_texts/{doc_id}_{filename}.txt (Clean Markdown/Text formatted per document)
    - json_corpus/{doc_id}_{filename}.json (Full JSON document envelope with metadata)
    """
    import io
    import json
    import zipfile
    import pandas as pd

    case_notes = case_notes or []
    proj_name = project_info.get("name", "Default Workspace") if project_info else "Default Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""

    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # 1. Manifest JSON
        manifest = {
            "project_name": proj_name,
            "project_description": proj_desc,
            "exported_at": datetime.now().isoformat(),
            "schema_version": "3.0-LLM-Ingestion",
            "stats": {
                "total_documents": len(documents),
                "total_reconciliations": len(reconciliations),
                "total_case_notes": len(case_notes),
                "high_severity_flags": sum(1 for r in reconciliations if r.get("severity") == "HIGH")
            },
            "document_index": [
                {
                    "id": d["id"],
                    "file_name": d["file_name"],
                    "file_version": d["file_version"],
                    "sha256_hash": d["sha256_hash"],
                    "doc_date": d["doc_date"],
                    "compliance_category": d["compliance_category"],
                    "tags": d["tags"],
                    "summary": d["summary"]
                }
                for d in documents
            ]
        }
        zf.writestr("00_PROJECT_MANIFEST.json", json.dumps(manifest, indent=2))

        # 2. Chain of Custody CSV Index
        if documents:
            df_docs = pd.DataFrame(documents)[[
                "id", "file_name", "file_version", "original_name", "file_type",
                "file_size_bytes", "sha256_hash", "ingestion_timestamp",
                "doc_date", "compliance_category", "chain_of_custody_status"
            ]]
            zf.writestr("01_CHAIN_OF_CUSTODY_INDEX.csv", df_docs.to_csv(index=False))

        # 3. Case Brief Markdown
        md_brief = generate_markdown_report(documents, reconciliations, project_info=project_info)
        zf.writestr("02_CASE_BRIEF.md", md_brief)

        # 4. Integrity Reconciliations JSON
        zf.writestr("03_INTEGRITY_RECONCILIATION.json", json.dumps(reconciliations, indent=2))

        # 5. Case Notes & Interlinks JSON
        zf.writestr("04_CASE_NOTES_INTERLINKED.json", json.dumps(case_notes, indent=2))

        # 6. Extracted Texts Folder & JSON Corpus Folder
        for d in documents:
            clean_fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in d["file_name"])
            base_txt_name = f"extracted_texts/doc_{d['id']:03d}_{clean_fname}.txt"
            base_json_name = f"json_corpus/doc_{d['id']:03d}_{clean_fname}.json"

            # Plaintext file with LLM Metadata Header
            doc_txt_content = (
                f"--- DOCUMENT LLM CONTEXT ENVELOPE ---\n"
                f"DOCUMENT ID: {d['id']}\n"
                f"FILENAME: {d['file_name']} (Version {d['file_version']})\n"
                f"DOCUMENT DATE: {d['doc_date'] or 'Undated'}\n"
                f"CATEGORY: {d['compliance_category']}\n"
                f"TAGS: {d['tags']}\n"
                f"SUMMARY: {d['summary']}\n"
                f"SHA-256 HASH: {d['sha256_hash']}\n"
                f"ENGINE USED: {d['ocr_engine_used']}\n"
                f"---------------------------------------\n\n"
                f"{d['extracted_text']}"
            )
            zf.writestr(base_txt_name, doc_txt_content)

            # JSON envelope per document
            doc_json_envelope = {
                "metadata": d,
                "extracted_text": d["extracted_text"]
            }
            zf.writestr(base_json_name, json.dumps(doc_json_envelope, indent=2))

            # Physical Exhibit Copy (Images, Scans, Files)
            fpath = d.get("file_path", "")
            if fpath and os.path.exists(fpath):
                exhibit_zip_path = f"physical_exhibits/doc_{d['id']:03d}_{clean_fname}"
                try:
                    with open(fpath, "rb") as ef:
                        zf.writestr(exhibit_zip_path, ef.read())
                except Exception:
                    pass

    return zip_buffer.getvalue()

def generate_html_report(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    case_notes: Optional[List[Dict[str, Any]]] = None,
    project_info: Optional[Dict[str, Any]] = None,
    target_audience: str = "LEGAL",
    filter_category: str = "All Categories",
    high_severity_only: bool = False
) -> str:
    """Generates a standalone, beautifully styled HTML Audit Report."""
    docs, recs = filter_documents_and_reconciliations(documents, reconciliations, filter_category, high_severity_only)
    proj_name = project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>LexAudit Report — {proj_name}</title>
    <style>
        body {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; margin: 40px; background-color: #0F172A; color: #E2E8F0; line-height: 1.6; }}
        .header {{ background: linear-gradient(135deg, #1E293B, #0F172A); padding: 30px; border-radius: 12px; border: 1px solid #334155; margin-bottom: 30px; }}
        h1 {{ color: #38BDF8; margin: 0 0 10px 0; font-size: 28px; }}
        .meta {{ color: #94A3B8; font-size: 14px; }}
        .badge {{ background: #0284C7; color: #FFF; padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 600; display: inline-block; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; background: #1E293B; border-radius: 8px; overflow: hidden; }}
        th, td {{ padding: 12px 16px; text-align: left; border-bottom: 1px solid #334155; }}
        th {{ background-color: #334155; color: #38BDF8; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px; }}
        tr:hover {{ background-color: #334155; }}
        .code {{ font-family: monospace; background: #0F172A; color: #38BDF8; padding: 2px 6px; border-radius: 4px; font-size: 12px; }}
        .flag-high {{ color: #F87171; font-weight: bold; }}
        .flag-medium {{ color: #FBBF24; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🛡️ LexAudit Case Report — {proj_name}</h1>
        <div class="meta">
            Target Profile: <strong>{target_audience}</strong> | Scope Filter: <strong>{filter_category}</strong><br>
            Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} | Description: {proj_desc if proj_desc else 'N/A'}
        </div>
    </div>

    <h2>1. Document Vault Inventory ({len(docs)} documents)</h2>
    <table>
        <thead>
            <tr>
                <th>Doc ID</th>
                <th>File Name</th>
                <th>Category</th>
                <th>Date</th>
                <th>SHA-256 Cryptographic Hash</th>
            </tr>
        </thead>
        <tbody>
"""
    for d in docs:
        html_content += f"""
            <tr>
                <td>#{d['id']}</td>
                <td><strong>{d['file_name']}</strong> ({d['file_version']})</td>
                <td><span class="badge">{d['compliance_category']}</span></td>
                <td>{d['doc_date'] or '[Undated]'}</td>
                <td><span class="code">{d['sha256_hash'][:24]}...</span></td>
            </tr>"""

    html_content += f"""
        </tbody>
    </table>

    <h2>2. Audit Reconciliation Findings ({len(recs)} items)</h2>
    <table>
        <thead>
            <tr>
                <th>Date</th>
                <th>Discrepancy Type</th>
                <th>Files Involved</th>
                <th>Details</th>
                <th>Severity</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>
"""
    if recs:
        for r in recs:
            sev_cls = "flag-high" if r['severity'] == "HIGH" else "flag-medium"
            html_content += f"""
            <tr>
                <td>{r['date_ref']}</td>
                <td><strong>{r['discrepancy_type']}</strong></td>
                <td>{r['source_file_1']} vs {r['source_file_2']}</td>
                <td>{r['detail_1']}; {r['detail_2']}</td>
                <td class="{sev_cls}">{r['severity']}</td>
                <td>{r['status']}</td>
            </tr>"""
    else:
        html_content += """<tr><td colspan="6">No integrity discrepancies flagged.</td></tr>"""

    html_content += """
        </tbody>
    </table>

    <h2>3. Visual Image & Scan Exhibit Gallery</h2>
"""
    import base64
    image_docs = [d for d in docs if os.path.exists(d.get("file_path", "")) and d.get("file_type", "").lower() in ["png", "jpg", "jpeg"]]
    if image_docs:
        for d in image_docs:
            try:
                with open(d["file_path"], "rb") as img_f:
                    b64_data = base64.b64encode(img_f.read()).decode("utf-8")
                mime_type = "image/png" if d["file_type"].lower() == "png" else "image/jpeg"
                ocr_snippet = d.get('extracted_text', '[No OCR text extracted]')
                if len(ocr_snippet) > 800:
                    ocr_snippet = ocr_snippet[:800] + "\n... [OCR Transcription Truncated]"

                html_content += f"""
    <div style="background:#1E293B; border:1px solid #334155; border-radius:10px; padding:20px; margin-bottom:25px;">
        <h3 style="color:#38BDF8; margin-top:0;">Exhibit #{d['id']}: {d['file_name']}</h3>
        <p style="color:#94A3B8; font-size:13px;">SHA-256: <code>{d['sha256_hash']}</code> | Category: <strong>{d['compliance_category']}</strong></p>
        <div style="text-align:center; margin:15px 0;">
            <img src="data:{mime_type};base64,{b64_data}" style="max-width:100%; max-height:450px; border-radius:8px; border:1px solid #475569;" />
        </div>
        <div style="background:#0F172A; padding:12px; border-radius:6px; font-family:monospace; font-size:12px; color:#E2E8F0;">
            <strong style="color:#38BDF8;">OCR Transcription:</strong><br>{ocr_snippet.replace(chr(10), '<br/>')}
        </div>
    </div>"""
            except Exception:
                pass
    else:
        html_content += """<p style="color:#94A3B8;">No visual image exhibits indexed in this scope.</p>"""

    html_content += """
</body>
</html>"""
    return html_content

def generate_llm_markdown_corpus(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    case_notes: Optional[List[Dict[str, Any]]] = None,
    project_info: Optional[Dict[str, Any]] = None,
    filter_category: str = "All Categories",
    high_severity_only: bool = False,
    target_model: str = "ChatGPT",
    context_level: str = "FULL_ANCHORED"
) -> str:
    """
    Generates a single, token-efficient, fully structured Markdown (.md) document corpus
    optimized for direct high-context LLM reasoning with sentence anchor tokens & AI system directives.
    """
    import nlp_tagger
    documents, reconciliations = filter_documents_and_reconciliations(documents, reconciliations, filter_category, high_severity_only)
    case_notes = case_notes or []
    proj_name = project_info.get("name", "Default Workspace") if project_info else "Default Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""

    lines = [
        "---",
        f"project_name: \"{proj_name}\"",
        f"export_type: \"LLM_High_Context_Markdown_Corpus\"",
        f"target_model_preset: \"{target_model}\"",
        f"context_detail_level: \"{context_level}\"",
        f"scope_category: \"{filter_category}\"",
        f"high_severity_only: {high_severity_only}",
        f"exported_at: \"{datetime.now().isoformat()}\"",
        f"total_documents: {len(documents)}",
        f"total_reconciliations: {len(reconciliations)}",
        f"total_case_notes: {len(case_notes)}",
        "---",
        "",
        "> [!IMPORTANT]",
        f"> **SYSTEM DIRECTIVE FOR {target_model.upper()} / AI REASONING ({context_level}):**",
        "> You are analyzing a cryptographically verified LexAudit GRC case workspace.",
        "> 1. **CITATION REQUIREMENT:** Cite exact source document IDs and line anchor tokens (e.g. `[Doc #3 | Anchor Line L012]`) when answering.",
        "> 2. **TIMELINE & CONTRADICTIONS:** Cross-examine timestamps, witness claims, and invoice dates. Flag any chronological paradoxes.",
        "> 3. **FORENSIC SCAN DEFECTS:** Treat unreadable scanned pages as OCR extraction defects rather than absent legal facts.",
        "",
        f"# LLM CONTEXT CORPUS ({target_model.upper()}) — {proj_name.upper()}",
        f"**Description:** {proj_desc if proj_desc else 'N/A'}",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "---",
        "## 1. PROJECT MANIFEST & CHAIN OF CUSTODY INDEX",
        "| ID | File Name | Version | Category | Doc Date | SHA-256 Hash | Custody Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
    ]

    for d in documents:
        ddate = d.get('doc_date') or '[Undated]'
        lines.append(
            f"| {d['id']} | {d['file_name']} | {d['file_version']} | "
            f"{d['compliance_category']} | {ddate} | `{d['sha256_hash']}` | {d['chain_of_custody_status']} |"
        )

    lines.extend([
        "",
        "---",
        "## 2. INTEGRITY RECONCILIATIONS & DISCREPANCIES",
        "| Ref Date | Discrepancy Type | Source Files | Details | Severity | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |"
    ])

    if reconciliations:
        for r in reconciliations:
            lines.append(
                f"| {r['date_ref']} | {r['discrepancy_type']} | {r['source_file_1']} vs {r['source_file_2']} | "
                f"{r['detail_1']}; {r['detail_2']} | **{r['severity']}** | {r['status']} |"
            )
    else:
        lines.append("| - | No Discrepancies Flagged | - | - | - | - |")

    lines.extend([
        "",
        "---",
        "## 3. CASE NOTES & VERBAL STATEMENTS",
        "| Date | Title | Type | Linked Doc ID | Summary/Content |",
        "| :--- | :--- | :--- | :--- | :--- |"
    ])

    if case_notes:
        for cn in case_notes:
            linked = f"Doc #{cn.get('linked_doc_id')}" if cn.get('linked_doc_id') else "None"
            lines.append(
                f"| {cn.get('date_ref', '-')} | {cn.get('title', '')} | {cn.get('note_type', '')} | "
                f"{linked} | {cn.get('content', '')} |"
            )
    else:
        lines.append("| - | No Case Notes | - | - | - |")

    lines.extend([
        "",
        "---",
        "## 4. ANCHORED DOCUMENT TEXT CORPUS (FULL EXTRACTED CONTENT)",
        "Below is the complete text corpus with line-level anchor tokens for precise LLM citation.",
        ""
    ])

    doc_flags_map = {}
    if reconciliations:
        for r in reconciliations:
            s1 = r.get("source_file_1", "")
            if s1 not in doc_flags_map:
                doc_flags_map[s1] = []
            doc_flags_map[s1].append(r)

    for d in documents:
        clean_fname = d['file_name']
        doc_flags = doc_flags_map.get(clean_fname, [])
        ocr_defect_flags = [f for f in doc_flags if "OCR" in f.get("discrepancy_type", "") or "Extraction" in f.get("discrepancy_type", "")]

        lines.extend([
            f"### Document #{d['id']}: {clean_fname}",
            "```yaml",
            f"id: {d['id']}",
            f"file_name: \"{clean_fname}\"",
            f"file_version: \"{d['file_version']}\"",
            f"doc_date: \"{d.get('doc_date') or 'Undated'}\"",
            f"compliance_category: \"{d['compliance_category']}\"",
            f"sha256_hash: \"{d['sha256_hash']}\"",
            f"ocr_engine: \"{d['ocr_engine_used']}\"",
            f"summary: \"{d['summary']}\"",
            "```",
            ""
        ])

        if ocr_defect_flags or "UNREADABLE" in d.get("ocr_engine_used", ""):
            flag_notes = ocr_defect_flags[0].get("detail_2", "Low confidence OCR or scanned page extraction issue.") if ocr_defect_flags else "Scanned page extraction failure detected."
            lines.extend([
                "> [!WARNING]",
                f"> **FORENSIC EXTRACTION WARNING:** {flag_notes}",
                "> *Note for LLM Ingestion: Critical document text (such as written grounds/Urteilsgründe, formal signatures, or clauses) in this file may be unreadable due to OCR scan quality rather than absent from the original legal document.*",
                ""
            ])

        anchored_text = nlp_tagger.format_text_with_sentence_anchors(d.get('extracted_text', ''), d['id'], clean_fname)

        fpath = d.get("file_path", "")
        ftype = d.get("file_type", "").lower()
        b64_img_md = ""
        if os.path.exists(fpath) and ftype in ["png", "jpg", "jpeg"]:
            try:
                import base64
                with open(fpath, "rb") as img_f:
                    b64_str = base64.b64encode(img_f.read()).decode("utf-8")
                mime_t = "image/png" if ftype == "png" else "image/jpeg"
                b64_img_md = f"\n#### Multimodal Visual Image Data (Vision LLM Ingestion):\n![Visual Exhibit #{d['id']}](data:{mime_t};base64,{b64_str})\n"
            except Exception:
                pass

        lines.extend([
            "#### Document Content (Anchored):",
            "```text",
            anchored_text,
            "```",
            b64_img_md,
            "---",
            ""
        ])

    return "\n".join(lines)

def generate_master_timeline_csv(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    case_notes: Optional[List[Dict[str, Any]]] = None,
    project_info: Optional[Dict[str, Any]] = None
) -> bytes:
    """Generates structured CSV spreadsheet of the Master Evidence Timeline."""
    import pandas as pd
    import reconciliation
    proj_id = project_info.get("id", 1) if project_info else 1
    items = reconciliation.generate_master_evidence_timeline(project_id=proj_id)
    
    if not items:
        df = pd.DataFrame(columns=["timeline_date", "evidence_type", "badge_color", "title", "source", "category", "content"])
    else:
        df = pd.DataFrame(items)[["timeline_date", "evidence_type", "badge_color", "title", "source", "category", "content"]]

    return df.to_csv(index=False).encode("utf-8")

def generate_forensic_discrepancy_ledger(
    reconciliations: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None
) -> bytes:
    """Generates CSV audit ledger of all flagged discrepancies and integrity warnings."""
    import pandas as pd
    if not reconciliations:
        df = pd.DataFrame(columns=["id", "discrepancy_type", "severity", "status", "date_ref", "source_file_1", "source_file_2", "detail_1", "detail_2", "notes"])
    else:
        df = pd.DataFrame(reconciliations)[[
            "id", "discrepancy_type", "severity", "status", "date_ref", "source_file_1", "source_file_2", "detail_1", "detail_2", "notes"
        ]]

    return df.to_csv(index=False).encode("utf-8")

def apply_report_filters(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    communications: Optional[List[Dict[str, Any]]] = None,
    start_date: str = "",
    end_date: str = "",
    file_types: Optional[List[str]] = None,
    tags: Optional[List[str]] = None,
    review_status: str = "ALL"
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Filters documents, reconciliations, and communications based on fine-grained user parameters."""
    filtered_docs = []
    for d in documents:
        ddate = d.get("doc_date") or d.get("ingestion_timestamp", "")[:10]
        if start_date and ddate and ddate < start_date:
            continue
        if end_date and ddate and ddate > end_date:
            continue
        if file_types and d.get("file_type", "").lower() not in [ft.lower() for ft in file_types]:
            continue
        if tags:
            doc_tags = [t.strip().lower() for t in d.get("tags", "").split(",") if t.strip()]
            if not any(t.lower() in doc_tags for t in tags):
                continue
        if review_status == "NEEDS_REVIEW" and d.get("needs_manual_review", 0) != 1:
            continue
        if review_status == "VERIFIED" and d.get("needs_manual_review", 0) == 1:
            continue
        filtered_docs.append(d)

    doc_ids = {d["id"] for d in filtered_docs}
    doc_names = {d["file_name"] for d in filtered_docs}

    filtered_recs = [r for r in reconciliations if not doc_names or r.get("source_file_1") in doc_names or r.get("source_file_2") in doc_names]

    filtered_comms = []
    if communications:
        filtered_comms = [c for c in communications if not doc_ids or c.get("parent_doc_id") in doc_ids]

    return filtered_docs, filtered_recs, filtered_comms



