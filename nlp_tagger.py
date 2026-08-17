import re
from datetime import datetime
from typing import Dict, List, Any, Tuple

# Compliance Categories and associated keyword patterns
COMPLIANCE_KEYWORDS = {
    "WhatsApp & Messenger Audit": [
        r"WhatsApp", r"Chat", r"Nachricht", r"Voice Message", r"Sprachnachricht",
        r"Medien ausgeschlossen", r"Media omitted", r"Attachment", r"Chatverlauf", r"Messenger"
    ],
    "Audio & Video Media": [
        r"Audio", r"Video", r"Transcript", r"Whisper", r"Duration", r"Sample Rate",
        r"Podcast", r"Aufnahme", r"Media File", r"Codec"
    ],
    "Arbeitszeit & Zeiterfassung": [
        r"Arbeitszeit", r"Zeiterfassung", r"Timebutler", r"Überstunden", r"Arbeitszeitschutz", 
        r"Stundenkonto", r"Schicht", r"Tagesarbeitszeit", r"Dienstplan", r"Pausenzeit"
    ],
    "DSGVO & Datenschutz": [
        r"DSGVO", r"GDPR", r"Datenschutz", r"Personenbezogene Daten", r"Betroffenenrechte", 
        r"Löschkonzept", r"Auftragsverarbeitung", r"AVV", r"Datenschutzbeauftragter"
    ],
    "Kündigung & HR": [
        r"Kündigung", r"Abmahnung", r"Aufhebungsvertrag", r"Fristlose Kündigung", 
        r"Arbeitsvertrag", r"Kündigungsfrist", r"Betriebsrat", r"Abfindung"
    ],
    "Zoll & Außenwirtschaft": [
        r"Zoll", r"EORI", r"Zolltarifnummer", r"Ausfuhrerklärung", r"ATLAS", 
        r"Zollanmeldung", r"Drittland", r"Ursprungszeugnis"
    ],
    "Fristen & Mahnung": [
        r"Frist", r"Fristablauf", r"Mahnung", r"Ausschlussfrist", r"Fälligkeit", 
        r"Verzugszeitraum", r"Nachfrist", r"Klagerhebung"
    ],
    "Mietrecht & Immobilien": [
        r"Miete", r"Mietvertrag", r"Kautionsabrechnung", r"Nebenkosten", r"Nutzungsentschädigung", 
        r"Übergabeprotokoll", r"Mietminderung"
    ],
    "Vertragsrecht & Compliance": [
        r"Vertrag", r"Vereinbarung", r"Vertragspartner", r"Klausel", r"Haftungsbeschränkung", 
        r"Vertraulichkeit", r"NDA", r"Compliance", r"Richtlinie"
    ],
    "Finanzen & Accounting": [
        r"Rechnung", r"Invoice", r"Zahlung", r"Umsatzsteuer", r"IBAN", r"Skonto", 
        r"Bruttobetrag", r"Nettobetrag", r"Buchung"
    ]
}

def parse_dates_from_text(text: str) -> Tuple[List[str], str]:
    """
    Extracts all dates from text in German/International/ISO/WhatsApp formats.
    Normalizes dates to YYYY-MM-DD.
    Returns (sorted_list_of_unique_normalized_dates, primary_document_date).
    """
    extracted_dates = set()

    # Pattern 1: ISO Format YYYY-MM-DD
    iso_matches = re.findall(r'\b(20\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b', text)
    for y, m, d in iso_matches:
        extracted_dates.add(f"{y}-{m}-{d}")

    # Pattern 2: German Format DD.MM.YYYY
    de_matches = re.findall(r'\b(0[1-9]|[12]\d|3[01])\.(0[1-9]|1[0-2])\.(20\d{2})\b', text)
    for d, m, y in de_matches:
        extracted_dates.add(f"{y}-{m}-{d}")

    # Pattern 3: Short German / WhatsApp Format DD.MM.YY (e.g. 15.02.26)
    short_de_matches = re.findall(r'\b(0[1-9]|[12]\d|3[01])\.(0[1-9]|1[0-2])\.(2[0-9])\b', text)
    for d, m, y in short_de_matches:
        extracted_dates.add(f"20{y}-{m}-{d}")

    # Pattern 4: Slash Format DD/MM/YYYY or MM/DD/YYYY
    slash_matches = re.findall(r'\b(0[1-9]|[12]\d|3[01])/(0[1-9]|1[0-2])/(20\d{2})\b', text)
    for d, m, y in slash_matches:
        extracted_dates.add(f"{y}-{m}-{d}")

    sorted_dates = sorted(list(extracted_dates))
    primary_date = sorted_dates[0] if sorted_dates else ""
    return sorted_dates, primary_date

def parse_financials_from_text(text: str) -> List[str]:
    """Extracts currency and financial figures from text."""
    financial_patterns = [
        r'€\s*[\d\.\,]+',                     # € 1.250,50
        r'[\d\.\,]+\s*EUR',                    # 1250,50 EUR
        r'\$\s*[\d\.\,]+',                     # $ 1,250.50
        r'[\d\.\,]+\s*€',                      # 1.250,50 €
        r'[\d\.\,]+\s*(?:CHF|USD|GBP)'         # 1000 CHF
    ]
    
    financials = set()
    for pattern in financial_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for m in matches:
            cleaned = m.strip()
            if any(char.isdigit() for char in cleaned):
                financials.add(cleaned)

    return sorted(list(financials))

def analyze_document_content(text: str, file_name: str = "") -> Dict[str, Any]:
    """
    Scans document text for dates, financial amounts, compliance tags,
    compliance category, and auto-generates a forensic summary.
    """
    dates, primary_date = parse_dates_from_text(text)
    financials = parse_financials_from_text(text)
    
    found_tags = set()
    category_scores = {}

    for category, keywords in COMPLIANCE_KEYWORDS.items():
        score = 0
        for kw in keywords:
            matches = re.findall(rf'\b{kw}\b', text, re.IGNORECASE)
            if matches:
                count = len(matches)
                score += count
                found_tags.add(kw)
        if score > 0:
            category_scores[category] = score

    # Select primary compliance category
    if category_scores:
        primary_category = max(category_scores, key=category_scores.get)
    else:
        primary_category = "General Legal / Audit"

    # Add general tags
    if financials:
        found_tags.add("Financials Identified")
    if dates:
        found_tags.add(f"{len(dates)} Timeline Point(s)")

    # Build forensic summary
    summary_sentences = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    
    # Pick non-header informative lines
    content_lines = [l for l in lines if not l.startswith("---") and len(l) > 15]
    if content_lines:
        summary_sentences = content_lines[:3]
        summary_text = " | ".join(summary_sentences)
        if len(summary_text) > 300:
            summary_text = summary_text[:297] + "..."
    else:
        summary_text = f"Forensic ingestion of {file_name}. Extracted {len(text)} characters of text."

    return {
        "dates": dates,
        "primary_date": primary_date,
        "financials": financials,
        "tags": sorted(list(found_tags)),
        "compliance_category": primary_category,
        "summary": summary_text
    }

def extract_key_sentences_and_references(text: str) -> List[Dict[str, Any]]:
    """
    Extracts key forensic sentences, dates, financial commitments, and cross-file references.
    """
    if not text or not text.strip():
        return []

    # Clean and split into sentences
    raw_sentences = re.split(r'(?<=[.!?])\s+|\n+', text)
    extracted_items = []

    REF_PATTERNS = [
        r'\b(?:Anlage|Annex|Exhibit)\s+[A-Za-z0-9\-_.]+\b',
        r'\bDokument\s*#\d+\b',
        r'\b[a-zA-Z0-9_\-]{4,}\.(?:pdf|csv|txt|docx|html)\b'
    ]

    GERMAN_COMMON_WORDS_IGNORE = {
        "vertrag", "vertrages", "vertraglichen", "vertragsende", "vertraglich", "vertrags",
        "schreiben", "schreiben wurde", "schreiben vom", "betreff", "reff", "reffen", "doch", "jedoch",
        "dokumentiert", "dokumentierten", "dokumentation", "dokumente", "dokument", "file", "ref", "pdf",
        "docx", "csv", "txt", "html", "urteil", "beschluss", "protokoll", "referenzennummer", "referenznummer"
    }

    for idx, sent in enumerate(raw_sentences):
        sent_clean = sent.strip()
        if len(sent_clean) < 15 or sent_clean.startswith("---") or sent_clean.startswith("==="):
            continue

        dates, _ = parse_dates_from_text(sent_clean)
        financials = parse_financials_from_text(sent_clean)
        
        # Check file/annex references
        file_refs = set()
        for pat in REF_PATTERNS:
            matches = re.findall(pat, sent_clean, re.IGNORECASE)
            for m in matches:
                clean_m = m.strip()
                if len(clean_m) > 3 and clean_m.lower() not in GERMAN_COMMON_WORDS_IGNORE:
                    file_refs.add(clean_m)

        is_key = False
        sent_type = "GENERAL"

        if file_refs:
            is_key = True
            sent_type = "CROSS_REFERENCE"
        elif dates:
            is_key = True
            sent_type = "DATE_CLAIM"
        elif financials:
            is_key = True
            sent_type = "FINANCIAL_CLAIM"
        elif any(w in sent_clean.lower() for w in ["kündigung", "frist", "vereinbarung", "urteil", "ladung", "mahnung", "abfindung", "schuldig"]):
            is_key = True
            sent_type = "LEGAL_NOTICE"

        if is_key:
            extracted_items.append({
                "sentence_index": idx + 1,
                "sentence": sent_clean,
                "type": sent_type,
                "dates": dates,
                "financials": financials,
                "file_references": sorted(list(file_refs))
            })

    return extracted_items

def format_text_with_sentence_anchors(text: str, doc_id: int, file_name: str) -> str:
    """
    Formats document text with AI source anchor tags [Doc #ID | Anchor Line N] 
    to enable precise LLM citation and high-context reasoning without hallucinations.
    """
    if not text or not text.strip():
        return f"[Doc #{doc_id} Empty Text]"

    lines = text.splitlines()
    anchored_lines = []
    line_no = 1

    for line in lines:
        l_str = line.strip()
        if not l_str:
            anchored_lines.append("")
            continue
        
        if l_str.startswith("---") or l_str.startswith("==="):
            anchored_lines.append(l_str)
        else:
            anchored_lines.append(f"‹Anchor Doc#{doc_id} L{line_no:03d}› {l_str}")
            line_no += 1

    return "\n".join(anchored_lines)

