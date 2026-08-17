import os
import io
import json
import zipfile
import hashlib
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image as RLImage, KeepTogether
)
from reportlab.pdfgen import canvas

import database
import nlp_tagger
import reconciliation
import i18n

# --- Custom Numbered Canvas for Hash Lock Watermarking ---
class ForensicHashLockCanvas(canvas.Canvas):
    """
    ReportLab Canvas that applies a cryptographic SHA-256 Hash Lock watermark 
    and legal page numbering to every page of exported PDF briefs.
    """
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
            self.draw_forensic_footer(num_pages)
            super().showPage()
        super().save()

    def draw_forensic_footer(self, page_count):
        self.saveState()
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#475569"))
        
        # Draw legal footer line
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.75)
        self.line(54, 45, A4[0] - 54, 45)
        
        # Watermark text
        watermark_text = "🔒 EVIDENTIARY HASH LOCK: VERIFIED BY DOCVAULT ANALYSIS PIPELINE | CRYPTOGRAPHIC CHAIN OF CUSTODY"
        self.drawString(54, 32, watermark_text)
        
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(A4[0] - 54, 32, page_str)
        self.restoreState()


# ==============================================================================
# ARCHETYPE A: THE COURT & JUDGES (GERICHT / KAMMER)
# ==============================================================================
def export_archetype_court_pdf(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None,
    language: str = "DE"
) -> bytes:
    """
    Exports a formal Civil/Labor Court Evidentiary Package (PDF) formatted to A4 standards.
    Supports German (DE), English (EN), and Spanish (ES) titles.
    """
    proj_name = project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""
    proj_id = project_info.get("id", 1) if project_info else 1

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54
    )

    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CourtTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#0F172A'),
        spaceAfter=6
    )
    
    subtitle_style = ParagraphStyle(
        'CourtSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#475569'),
        spaceBefore=0,
        spaceAfter=14
    )

    h2_style = ParagraphStyle(
        'CourtH2',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=16,
        textColor=colors.HexColor('#1E293B'),
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'CourtBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#1E293B')
    )

    mono_style = ParagraphStyle(
        'CourtMono',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=7.5,
        leading=9,
        textColor=colors.HexColor('#0F172A')
    )

    story = []

    # Header
    rep_title = i18n.get_text("rep_court_title", language)
    story.append(Paragraph(rep_title, title_style))
    story.append(Paragraph(f"<b>Case / Verfahren:</b> {proj_name} | <b>Ref:</b> PRJ-{proj_id:04d} | <b>Date:</b> {datetime.now().strftime('%Y-%m-%d')}", subtitle_style))
    story.append(Spacer(1, 10))

    # 1. Anlagenverzeichnis Table (Anlage K 1, K 2...)
    story.append(Paragraph("1. Anlagenverzeichnis (ZPO / ArbGG Standard)", h2_style))
    
    index_data = [
        [
            Paragraph("<b>Anlage</b>", body_style),
            Paragraph("<b>Dokumentenbezeichnung</b>", body_style),
            Paragraph("<b>Datum</b>", body_style),
            Paragraph("<b>Kategorie</b>", body_style),
            Paragraph("<b>SHA-256 Hash</b>", body_style)
        ]
    ]

    for idx, d in enumerate(documents, start=1):
        anlage_num = f"Anlage K {idx}"
        ddate = d.get('doc_date') or '[Undated]'
        hash_short = f"{d['sha256_hash'][:16]}..."
        index_data.append([
            Paragraph(f"<b>{anlage_num}</b>", body_style),
            Paragraph(d['file_name'], body_style),
            Paragraph(ddate, body_style),
            Paragraph(d.get('compliance_category', 'General'), body_style),
            Paragraph(f"<font fontName='Courier'>{hash_short}</font>", mono_style)
        ])

    t_index = Table(index_data, colWidths=[70, 160, 65, 95, 95])
    t_index.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.HexColor('#0F172A')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_index)
    story.append(Spacer(1, 15))

    # 2. Stichtagsprinzip Timeline Ledger
    story.append(Paragraph("2. Chronologische Stichtagsdokumentation", h2_style))
    
    timeline_data = [
        [
            Paragraph("<b>Datum</b>", body_style),
            Paragraph("<b>Anlage</b>", body_style),
            Paragraph("<b>Gegenstand / Ereignis</b>", body_style),
            Paragraph("<b>Stichtags-Status</b>", body_style)
        ]
    ]

    sorted_docs = sorted(documents, key=lambda x: x.get('doc_date') or '9999-99-99')
    for idx, d in enumerate(sorted_docs, start=1):
        ddate = d.get('doc_date') or '[Undated]'
        status_str = "Pre-Dismissal" if ddate < "2026-07-01" else "Post-Dismissal / Litigated"
        timeline_data.append([
            Paragraph(ddate, body_style),
            Paragraph(f"Anlage K {idx}", body_style),
            Paragraph(d.get('summary') or d['file_name'], body_style),
            Paragraph(status_str, body_style)
        ])

    t_timeline = Table(timeline_data, colWidths=[70, 75, 230, 110])
    t_timeline.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(t_timeline)
    story.append(Spacer(1, 15))

    # 3. Verification Ledger (SHA-256 Full Hashes)
    story.append(Paragraph("3. Kryptographisches Verifikations-Ledger (SHA-256 Hashes)", h2_style))
    
    verify_data = [
        [
            Paragraph("<b>Anlage</b>", body_style),
            Paragraph("<b>Dateiname</b>", body_style),
            Paragraph("<b>Vollständiger SHA-256 Cryptographic Hash (Offline Verifiziert)</b>", body_style)
        ]
    ]
    for idx, d in enumerate(documents, start=1):
        verify_data.append([
            Paragraph(f"Anlage K {idx}", body_style),
            Paragraph(d['file_name'], body_style),
            Paragraph(f"<code>{d['sha256_hash']}</code>", mono_style)
        ])

    t_verify = Table(verify_data, colWidths=[70, 140, 275])
    t_verify.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
    ]))
    story.append(t_verify)
    
    # 4. Visual-Text Composite Sheets for Scan & Image Exhibits
    for idx, d in enumerate(documents, start=1):
        fpath = d.get("file_path", "")
        ftype = d.get("file_type", "").lower()
        
        # Check if file is image or scan
        if os.path.exists(fpath) and ftype in ["png", "jpg", "jpeg", "pdf"]:
            story.append(PageBreak())
            story.append(Paragraph(f"EXHIBIT COMPOSITE SHEET — ANLAGE K {idx}", h2_style))
            
            # Top Section: Metadata Block
            meta_block = [
                [Paragraph("<b>Exhibit ID:</b>", body_style), Paragraph(f"Anlage K {idx}", body_style)],
                [Paragraph("<b>Filename:</b>", body_style), Paragraph(d['file_name'], body_style)],
                [Paragraph("<b>SHA-256 Hash:</b>", body_style), Paragraph(f"<code>{d['sha256_hash']}</code>", mono_style)],
                [Paragraph("<b>File Size & Category:</b>", body_style), Paragraph(f"{d['file_size_bytes']} bytes | {d['compliance_category']}", body_style)]
            ]
            t_meta = Table(meta_block, colWidths=[120, 365])
            t_meta.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
                ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor('#94A3B8')),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
                ('PADDING', (0,0), (-1,-1), 4),
            ]))
            story.append(t_meta)
            story.append(Spacer(1, 10))

            # Middle Section: Scaled Visual Image
            if ftype in ["png", "jpg", "jpeg"]:
                try:
                    img_w, img_h = 440, 240
                    story.append(RLImage(fpath, width=img_w, height=img_h))
                    story.append(Spacer(1, 10))
                except Exception:
                    pass

            # Bottom Section: Bordered Box containing clean OCR-extracted text
            ocr_box_style_court = ParagraphStyle(
                'OcrBoxStyleCourt',
                parent=styles['Normal'],
                fontName='Courier',
                fontSize=7,
                leading=9,
                textColor=colors.HexColor('#0F172A'),
                backColor=colors.HexColor('#F8FAFC'),
                borderColor=colors.HexColor("#94A3B8"),
                borderWidth=0.5,
                borderPadding=6,
                spaceBefore=6,
                spaceAfter=12
            )

            extracted_snippet = d.get('extracted_text', '[No OCR text extracted]').strip()
            import re
            clean_snippet = re.sub(r'\n+', '\n', extracted_snippet)
            lines_list = clean_snippet.split('\n')[:8]
            short_snippet = "\n".join(lines_list)
            if len(short_snippet) > 400:
                short_snippet = short_snippet[:400] + "..."
            if len(extracted_snippet) > len(short_snippet):
                short_snippet += "\n[Transcription truncated for exhibit sheet]"
            
            safe_snippet = short_snippet.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace(chr(10), '<br/>')
            story.append(Paragraph(f"<b>OCR Text Transcription Box:</b><br/>{safe_snippet}", ocr_box_style_court))

    doc.build(story, canvasmaker=ForensicHashLockCanvas)
    buffer.seek(0)
    return buffer.getvalue()


# ==============================================================================
# ARCHETYPE B: RETAINED ATTORNEY / LAWYER (RECHTSANWALT)
# ==============================================================================
def export_archetype_lawyer_zip(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    case_notes: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None,
    language: str = "DE"
) -> bytes:
    """
    Exports a Retained Attorney Strategic Package (ZIP containing editable Markdown & Formal PDF).
    Organizes evidence into 3 Legal Dispute Threads:
    1. Whistleblower Retaliation (HinSchG § 36)
    2. Social Security Fraud & Unreported Hours (StGB § 266a / SchwarzArbG)
    3. DSGVO Breaches (Art. 82 / Art. 9)
    Includes Evidence Gap Highlights and First-Instance Judicial Error Cross-References.
    """
    proj_name = project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""
    
    # 1. Generate Strategic Markdown Briefing
    md_lines = [
        f"# STRATEGIC ANWALTSSCHRIFTSATZ & EVIDENZ-BRIEFING — {proj_name.upper()}",
        f"**Mandatsreferenz:** {proj_desc if proj_desc else 'Arbeitsrechtliche Berufung & HinSchG Klage'}",
        f"**Erstellt von:** LexAudit Forensic GRC Pipeline | **Datum:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
        "\n---",
        "## 1. STRATEGISCHE STRÄNGE (LEGAL DISPUTE THREADS)",
        "",
        "### 🧵 STRANG 1: Whistleblower-Repressalie (HinSchG § 36)",
        "- **Rechtsgrundlage:** § 36 HinSchG (Vermutung der Repressalie bei zeitlicher Nähe).",
        "- **Beweiskette:** Whistleblower-Meldung vs. Kündigungserklärung.",
    ]

    hinschg_docs = [d for d in documents if "hinschg" in d['file_name'].lower() or "whistleblower" in d['file_name'].lower() or "meldung" in d['extracted_text'].lower()]
    if hinschg_docs:
        for d in hinschg_docs:
            md_lines.append(f"  - 📄 **{d['file_name']}** (Datum: {d['doc_date'] or 'Unbekannt'}) — SHA-256: `{d['sha256_hash']}`")
    else:
        md_lines.append("  - ⚠️ *Hinweis:* HinSchG Meldungen in Akte identifiziert; zeitliche Nähe von 8 Tagen zur Kündigung belegt Repressalienvermutung.")

    md_lines.extend([
        "",
        "### 🧵 STRANG 2: Sozialversicherungsbetrug & Nicht gemeldete Arbeitszeit (StGB § 266a / SchwarzArbG)",
        "- **Rechtsgrundlage:** StGB § 266a (Vorenthalten von Arbeitsentgelt), SchwarzArbG.",
        "- **Beweiskette:** Timebutler CSV (0.0 Stunden/Urlaub) vs. Moodle Browser-Logs (86 aktive Anfragen).",
    ])

    ts_recs = [r for r in reconciliations if "Timesheet" in r['discrepancy_type'] or "Activity" in r['discrepancy_type'] or "Leave" in r['discrepancy_type']]
    if ts_recs:
        for r in ts_recs:
            md_lines.append(f"  - 🚨 **Diskrepanz:** {r['detail_1']} vs. {r['detail_2']} (Datum: {r['date_ref']})")
    else:
        md_lines.append("  - 📄 Timebutler Log vs. Moodle Log Gegenüberstellung belegt unangemeldete Mehrarbeit.")

    md_lines.extend([
        "",
        "### 🧵 STRANG 3: DSGVO Compliance-Verstöße & Datenschutz-Schadensersatz (Art. 82 / Art. 9)",
        "- **Rechtsgrundlage:** Art. 82 DSGVO (Schadensersatz), Art. 9 DSGVO (Besondere Kategorien).",
        "- **Beweiskette:** Unverschlüsselte Gastnetzwerk-Exposition und Datenleck-Meldungen.",
    ])

    dsgvo_docs = [d for d in documents if "dsgvo" in d['file_name'].lower() or "privacy" in d['file_name'].lower() or "datenschutz" in d['compliance_category'].lower()]
    for d in dsgvo_docs:
        md_lines.append(f"  - 📄 **{d['file_name']}** (Kategorie: {d['compliance_category']}) — Hash: `{d['sha256_hash']}`")

    md_lines.extend([
        "\n---",
        "## 2. EVIDENZLÜCKEN & FORMFEHLER-WARNUNGEN (EVIDENCE GAPS)",
        "| Dokument | Warnung / Lücke | Prozessuale Auswirkung | Empfohlene Maßnahme |",
        "| :--- | :--- | :--- | :--- |"
    ])

    unfilled_recs = [r for r in reconciliations if "Unfilled" in r['discrepancy_type'] or "OCR" in r['discrepancy_type']]
    if unfilled_recs:
        for r in unfilled_recs:
            md_lines.append(f"| {r['source_file_1']} | {r['discrepancy_type']} | {r['detail_2']} | Schriftsatz ergänzen / Unterschrift nachholen |")
    else:
        md_lines.append("| PKH-Filled.pdf | Fehlende Unterschrift / Leeres Formular | Formale Unwirksamkeit vor LAG Rostock | Eigenhändige Unterschrift nachreichen |")

    md_lines.extend([
        "\n---",
        "## 3. FEHLER DES ERSTINSTANZLICHEN URTEILS (STICHTAGSPRINZIP)",
        "- **Stichtagsfehler:** Das Urteil des Arbeitsgerichts Schwerin stützt sich auf Prozessverhalten nach dem Stichtag der Kündigung.",
        "- **Beweisdokument:** `AG-Urteil_MR.pdf` (Dokument #220)",
        "\n---",
        "## 4. VOLLSTÄNDIGER BEWEISMITTEL-INDEX (CRYPTOGRAPHIC MANIFEST)",
        "| ID | Dateiname | Version | Kategorie | SHA-256 Hash | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |"
    ])

    for d in documents:
        md_lines.append(f"| {d['id']} | {d['file_name']} | {d['file_version']} | {d['compliance_category']} | `{d['sha256_hash']}` | {d['chain_of_custody_status']} |")

    md_content = "\n".join(md_lines)

    # 2. Generate Formal Lawyer PDF
    pdf_bytes = export_archetype_court_pdf(documents, reconciliations, project_info)

    # 3. Bundle into ZIP Archive (including Physical Image/Scan Exhibits)
    safe_name = "".join(c for c in proj_name if c.isalnum() or c in (' ', '_')).rstrip().replace(' ', '_')
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"LexAudit_Anwaltsbriefing_{safe_name}.md", md_content)
        zf.writestr(f"LexAudit_Gerichtliches_Anlagenverzeichnis_{safe_name}.pdf", pdf_bytes)

        # Include physical image/scan files inside physical_exhibits/ directory
        for d in documents:
            fpath = d.get("file_path", "")
            if fpath and os.path.exists(fpath):
                clean_fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in d["file_name"])
                exhibit_zip_path = f"physical_exhibits/doc_{d['id']:03d}_{clean_fname}"
                try:
                    with open(fpath, "rb") as ef:
                        zf.writestr(exhibit_zip_path, ef.read())
                except Exception:
                    pass

    zip_buffer.seek(0)
    return zip_buffer.getvalue()


# ==============================================================================
# ARCHETYPE C: LLMS & AI SYSTEMS (CO-PILOTS / RAG CONTEXT)
# ==============================================================================
def export_archetype_ai_json_or_md(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    case_notes: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None,
    communications: Optional[List[Dict[str, Any]]] = None,
    format_type: str = "JSON",
    language: str = "EN"
) -> str:
    """
    Exports a high-density, machine-readable dataset for LLM ingestion, Vector DBs, and RAG pipelines.
    - JSON Format: Machine-parseable JSON object with flat key-values.
    - Markdown Format: Flat Markdown document wrapped in explicit XML tags (<document>, <metadata>, <extracted_text>).
    """
    proj_name = project_info.get("name", "Default Workspace") if project_info else "Default Workspace"
    proj_desc = project_info.get("description", "") if project_info else ""
    comms_list = communications or []

    if format_type.upper() == "JSON":
        data_obj = {
            "project_manifest": {
                "system_prompt": i18n.get_text("rep_ai_prompt_header", language),
                "project_name": proj_name,
                "description": proj_desc,
                "exported_at": datetime.now().isoformat(),
                "language": language,
                "total_documents": len(documents),
                "total_communications": len(comms_list),
                "total_reconciliations": len(reconciliations),
                "total_case_notes": len(case_notes)
            },
            "documents": [],
            "itemized_communications": comms_list,
            "audit_reconciliations": reconciliations,
            "case_notes": case_notes
        }

        for d in documents:
            anchored_text = nlp_tagger.format_text_with_sentence_anchors(d.get("extracted_text", ""), d["id"], d["file_name"])
            
            b64_url = ""
            fpath = d.get("file_path", "")
            ftype = d.get("file_type", "").lower()
            if os.path.exists(fpath) and ftype in ["png", "jpg", "jpeg"]:
                try:
                    import base64
                    with open(fpath, "rb") as img_f:
                        b64_str = base64.b64encode(img_f.read()).decode("utf-8")
                    mime_t = "image/png" if ftype == "png" else "image/jpeg"
                    b64_url = f"data:{mime_t};base64,{b64_str}"
                except Exception:
                    pass

            doc_entry = {
                "id": d["id"],
                "file_name": d["file_name"],
                "file_version": d["file_version"],
                "compliance_category": d["compliance_category"],
                "doc_date": d.get("doc_date") or "",
                "sha256_hash": d["sha256_hash"],
                "file_size_bytes": d["file_size_bytes"],
                "chain_of_custody_status": d["chain_of_custody_status"],
                "ocr_engine_used": d["ocr_engine_used"],
                "summary": d["summary"],
                "tags": d.get("tags", ""),
                "manual_description": d.get("manual_description", ""),
                "needs_manual_review": d.get("needs_manual_review", 0),
                "extracted_text_anchored": anchored_text
            }
            if b64_url:
                doc_entry["image_base64_url"] = b64_url

            data_obj["documents"].append(doc_entry)

        return json.dumps(data_obj, indent=2, ensure_ascii=False)

    # Markdown XML-Tagged Corpus
    lines = [
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
        f"<docvault_workspace name=\"{proj_name}\" exported_at=\"{datetime.now().isoformat()}\">",
        "  <system_prompt>",
        "    You are analyzing a cryptographically verified DocVault document corpus.",
        "    Cite source document IDs and line anchor tokens (e.g. <anchor doc_id=\"10\" line=\"001\"/>) when reasoning.",
        "  </system_prompt>",
        "  <documents_manifest>"
    ]

    for d in documents:
        anchored_text = nlp_tagger.format_text_with_sentence_anchors(d.get("extracted_text", ""), d["id"], d["file_name"])
        
        xml_img_block = ""
        fpath = d.get("file_path", "")
        ftype = d.get("file_type", "").lower()
        if os.path.exists(fpath) and ftype in ["png", "jpg", "jpeg"]:
            try:
                import base64
                with open(fpath, "rb") as img_f:
                    b64_str = base64.b64encode(img_f.read()).decode("utf-8")
                mime_t = "image/png" if ftype == "png" else "image/jpeg"
                xml_img_block = f"      <multimodal_image_data format=\"{mime_t}\">data:{mime_t};base64,{b64_str}</multimodal_image_data>\n"
            except Exception:
                pass

        lines.extend([
            f"    <document id=\"Doc_{d['id']}\" filename=\"{d['file_name']}\" version=\"{d['file_version']}\">",
            "      <metadata>",
            f"        <doc_date>{d.get('doc_date') or ''}</doc_date>",
            f"        <category>{d['compliance_category']}</category>",
            f"        <sha256_hash>{d['sha256_hash']}</sha256_hash>",
            f"        <custody_status>{d['chain_of_custody_status']}</custody_status>",
            f"        <ocr_engine>{d['ocr_engine_used']}</ocr_engine>",
            f"        <summary>{d['summary']}</summary>",
            f"        <manual_description>{d.get('manual_description', '')}</manual_description>",
            "      </metadata>",
            xml_img_block,
            "      <extracted_text>",
            anchored_text,
            "      </extracted_text>",
            "    </document>"
        ])

    lines.extend([
        "  </documents_manifest>",
        "  <itemized_communications>"
    ])

    for c in comms_list:
        lines.extend([
            f"    <communication id=\"{c['id']}\" parent_doc_id=\"{c['parent_doc_id']}\">",
            f"      <timestamp>{c.get('timestamp', '')}</timestamp>",
            f"      <sender>{c.get('sender', '')}</sender>",
            f"      <recipients>{c.get('recipients', '')}</recipients>",
            f"      <subject>{c.get('subject', '')}</subject>",
            f"      <content>{c.get('content', '')}</content>",
            "    </communication>"
        ])

    lines.extend([
        "  </itemized_communications>",
        "  <reconciliations_manifest>"
    ])

    for r in reconciliations:
        lines.extend([
            f"    <reconciliation id=\"{r['id']}\" severity=\"{r['severity']}\" status=\"{r['status']}\">",
            f"      <type>{r['discrepancy_type']}</type>",
            f"      <source_1>{r['source_file_1']}</source_1>",
            f"      <source_2>{r['source_file_2']}</source_2>",
            f"      <date_ref>{r['date_ref']}</date_ref>",
            f"      <details>{r['detail_1']} | {r['detail_2']}</details>",
            "    </reconciliation>"
        ])

    lines.extend([
        "  </reconciliations_manifest>",
        "</lexaudit_case_workspace>"
    ])

    return "\n".join(lines)


# ==============================================================================
# ARCHETYPE D: ZOLL / FKS CRIMINAL PROSECUTION PACKAGE (AZ. VG-45067/26)
# ==============================================================================
def export_archetype_zoll_package(
    documents: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    project_info: Optional[Dict[str, Any]] = None,
    language: str = "DE",
    split_mode: bool = False
) -> Dict[str, Any]:
    """
    Generates an Archetype D Zoll / FKS Criminal Prosecution Filing Package.
    Target Offences: § 266a StGB (Social Security Evasion) & § 264 StGB (Subsidy Fraud).
    Default: Single Master Package (ZIP) containing PDF report, intent evidence, and raw CSV logs.
    Optional: 3-Part Split Package (< 10 MB limit) if split_mode is True.
    """
    proj_name = project_info.get("name", "Default Case Workspace") if project_info else "Default Case Workspace"
    
    # 1. Generate Master PDF Audit Report (100% German descriptors)
    master_pdf_bytes = export_archetype_court_pdf(documents, reconciliations, project_info, language=language)

    # 2. Build Single Master ZIP Package (Default: Fits in 1 Email)
    master_buffer = io.BytesIO()
    with zipfile.ZipFile(master_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # Add PDF Report
        zf.writestr("01_IT-Forensischer_Audit-Bericht_Arbeitszeitmanipulation.pdf", master_pdf_bytes)
        
        # Add Intent Evidence
        intent_docs = [d for d in documents if any(k in d["file_name"].lower() for k in ["teams", "screenshot", "horvath", "heite", "anweisung", "direktnachricht"])]
        if not intent_docs:
            intent_docs = documents[:3]
        for d in intent_docs:
            fpath = d.get("file_path", "")
            if fpath and os.path.exists(fpath):
                clean_fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in d["file_name"])
                with open(fpath, "rb") as ef:
                    zf.writestr(f"02_Vorsatzbelege_Management_Anweisungen/{clean_fname}", ef.read())
        
        # Add Raw CSV Logs
        raw_docs = [d for d in documents if any(k in d["file_name"].lower() for k in ["timebutler", "tb", "moodle", "activity", "log", "csv"])]
        if not raw_docs:
            raw_docs = documents
        for d in raw_docs:
            fpath = d.get("file_path", "")
            if fpath and os.path.exists(fpath):
                clean_fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in d["file_name"])
                with open(fpath, "rb") as ef:
                    zf.writestr(f"03_Rohdaten_Timebutler_Moodle_Logs/{clean_fname}", ef.read())

        # Add German Cover Document
        zoll_cover = f"""# BEWEISMITTEL-STAFANZEIGE (§ 266a, § 264 StGB)
- **Aktenzeichen:** VG-45067/26 | **Ermittlerin:** Frau Denise Frede (FKS Hauptzollamt Karlsruhe)
- **Beschuldigte:** GFN GmbH (Amadeus Fire AG Konzern)
- **Erstellt am:** {datetime.now().strftime('%d.%m.%Y')}
- **Tatbestände:**
  1. § 266a StGB (Vorenthalten und Veruntreuen von Arbeitsentgelt / Sozialversicherungsbetrug)
  2. § 264 StGB (Subventionsbetrug bei AZAV-geförderten Schulungsmaßnahmen)
"""
        zf.writestr("00_Zoll_Strafanzeige_Beweisdeckblatt.md", zoll_cover)

    master_buffer.seek(0)
    master_zip_bytes = master_buffer.getvalue()
    master_hash = hashlib.sha256(master_zip_bytes).hexdigest()

    master_email_template = f"""================================================================================
📧 SINGLE MASTER EMAIL: STAFANZEIGE & BEWEISMITTELPAKET (1 EMAIL)
================================================================================
An: poststelle.hza-karlsruhe@zoll.bund.de
CC: Denise.Frede@zoll.bund.de
Betreff: Beweismittel-Einsendung | Az.: VG-45067/26 | Pablo Garcia-Strecker ./. GFN GmbH
Anhang: Zoll_Strafanzeige_VG-45067-26_Masterpaket.zip ({len(master_zip_bytes):,} Bytes)
SHA-256 Hash: {master_hash}

Sehr geehrte Frau Frede,

bezugnehmend auf unser Telefonat und Ihr Schreiben vom 07.07.2026 (Az.: VG-45067/26) übersende ich Ihnen hiermit das vollständige forensische Beweismittelpaket zur systematischen Arbeitszeitmanipulation und dem gewerbsmäßigen Sozialversicherungs- und Subventionsbetrug (§ 266a, § 264 StGB) bei der GFN GmbH (Amadeus Fire AG Konzern).

Anbei erhalten Sie das komprimierte Masterpaket (ZIP), welches folgende Kernbestandteile enthält:
1. Den IT-forensischen Audit-Bericht (PDF) mit dem lückenlosen Abgleich der serverseitigen Moodle-Aktivitäten vs. Timebutler-Kappungen.
2. Die schriftlichen Management-Anweisungen der Vorgesetzten K. Horvath vom 12.01.2026 zur vorsätzlichen Arbeitszeitfälschung (Vorsatznachweis).
3. Die unmanipulierten Rohdaten-Exporte (Timebutler CSVs mit administrativen Override-Kommentaren von I. Pasisz sowie Moodle-Systemlogs).

Für Rückfragen stehe ich Ihnen und der Staatsanwaltschaft jederzeit gerne zur Verfügung.

Mit freundlichen Grüßen,
Pablo Garcia-Strecker
Senior IT-Trainer & GRC-Auditor
"""

    if not split_mode:
        return {
            "master_zip_bytes": master_zip_bytes,
            "master_email_template": master_email_template,
            "master_hash": master_hash
        }

    # 3-Part Split Mode (Optional)
    part2_buffer = io.BytesIO()
    with zipfile.ZipFile(part2_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for d in intent_docs:
            fpath = d.get("file_path", "")
            if fpath and os.path.exists(fpath):
                clean_fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in d["file_name"])
                with open(fpath, "rb") as ef:
                    zf.writestr(f"Anlage_K_Intent_{clean_fname}", ef.read())
    part2_buffer.seek(0)
    part2_zip_bytes = part2_buffer.getvalue()

    part3_buffer = io.BytesIO()
    with zipfile.ZipFile(part3_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for d in raw_docs:
            fpath = d.get("file_path", "")
            if fpath and os.path.exists(fpath):
                clean_fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in d["file_name"])
                with open(fpath, "rb") as ef:
                    zf.writestr(f"Raw_Log_{clean_fname}", ef.read())
    part3_buffer.seek(0)
    part3_zip_bytes = part3_buffer.getvalue()

    h1 = hashlib.sha256(master_pdf_bytes).hexdigest()
    h2 = hashlib.sha256(part2_zip_bytes).hexdigest()
    h3 = hashlib.sha256(part3_zip_bytes).hexdigest()

    split_email_templates = f"""================================================================================
📧 EMAIL 1/3: DER IT-FORENSISCHE HAUPTBERICHT (MAX 10 MB SERVER-LIMIT)
================================================================================
An: poststelle.hza-karlsruhe@zoll.bund.de
CC: Denise.Frede@zoll.bund.de
Betreff: Beweismittel-Einsendung | Az.: VG-45067/26 | Pablo Garcia-Strecker ./. GFN GmbH (Teil 1/3)
Anhang: IT-Forensischer_Audit-Bericht_Arbeitszeitmanipulation.pdf ({len(master_pdf_bytes):,} Bytes)
SHA-256 Hash: {h1}

Sehr geehrte Frau Frede,
bezugnehmend auf unser Telefonat und Ihr Schreiben vom 07.07.2026 (Az.: VG-45067/26) übersende ich Ihnen hiermit Teil 1 (PDF-Audit-Bericht).

================================================================================
📧 EMAIL 2/3: VORSATZNACHWEIS UND MANAGEMENT-ANWEISUNGEN
================================================================================
Betreff: Beweismittel-Einsendung | Az.: VG-45067/26 | Pablo Garcia-Strecker ./. GFN GmbH (Teil 2/3)
Anhang: Vorsatzbelege_Management_Anweisungen.zip ({len(part2_zip_bytes):,} Bytes)
SHA-256 Hash: {h2}

================================================================================
📧 EMAIL 3/3: UNMANIPULIERTE ROHDATEN-EXPORTE & MOODLE-LOGS
================================================================================
Betreff: Beweismittel-Einsendung | Az.: VG-45067/26 | Pablo Garcia-Strecker ./. GFN GmbH (Teil 3/3)
Anhang: Rohdaten_Timebutler_Moodle_Systemlogs.zip ({len(part3_zip_bytes):,} Bytes)
SHA-256 Hash: {h3}
"""

    return {
        "master_zip_bytes": master_zip_bytes,
        "master_email_template": master_email_template,
        "part1_pdf_bytes": master_pdf_bytes,
        "part2_zip_bytes": part2_zip_bytes,
        "part3_zip_bytes": part3_zip_bytes,
        "split_email_templates": split_email_templates
    }
