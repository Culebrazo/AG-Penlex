import os
import io
import re
import hashlib
from datetime import datetime
import pandas as pd
import numpy as np
from typing import Tuple, Callable, Optional
from PIL import Image
import pymupdf as fitz  # PyMuPDF
import pdfplumber
import pytesseract


# Try importing RapidOCR for zero-config pure Python OCR
try:
    from rapidocr_onnxruntime import RapidOCR
    _rapidocr_engine = RapidOCR()
    _rapidocr_available = True
except Exception:
    _rapidocr_engine = None
    _rapidocr_available = False

# Common Tesseract OCR binary paths on Windows
TESSERACT_COMMON_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
    r"C:\Tools\tesseract\tesseract.exe"
]

def configure_tesseract_path(custom_path: str = "") -> bool:
    """Configures pytesseract command path if binary is found."""
    if custom_path and os.path.exists(custom_path):
        pytesseract.pytesseract.tesseract_cmd = custom_path
        return True
    
    for path in TESSERACT_COMMON_PATHS:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            return True
            
    return False

# Initialize auto path configuration
_tesseract_available = configure_tesseract_path()

def is_tesseract_installed() -> bool:
    """Check if tesseract binary is accessible."""
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False

def evaluate_text_quality(text: str) -> Dict[str, Any]:
    """
    Evaluates extracted text for readability, word density, and garbled symbols.
    Prevents silent extraction failures on scanned PDFs with corrupted text vectors.
    """
    if not text or not text.strip():
        return {
            "is_sufficient": False,
            "quality_score": 0.0,
            "word_count": 0,
            "printable_ratio": 0.0,
            "reason": "EMPTY_TEXT"
        }

    clean_text = text.strip()
    words = [w for w in re.split(r'\s+', clean_text) if w]
    word_count = len(words)
    total_chars = len(clean_text)

    # Count printable letters & numbers vs control/special characters
    printable_chars = sum(1 for c in clean_text if c.isalnum() or c in " .,;:'\"-_\n\t()[]/$%€@#&*+=")
    printable_ratio = printable_chars / max(total_chars, 1)

    # Average word length (garbled OCR or font mappings produce single-char runs or massive 50+ char random strings)
    valid_length_words = [w for w in words if 2 <= len(w) <= 35 and any(c.isalnum() for c in w)]
    valid_word_ratio = len(valid_length_words) / max(word_count, 1)

    # Quality score (0.0 to 1.0)
    score = (printable_ratio * 0.4) + (valid_word_ratio * 0.4) + (min(word_count / 15.0, 1.0) * 0.2)

    is_sufficient = (
        word_count >= 10 and 
        printable_ratio >= 0.70 and 
        valid_word_ratio >= 0.50 and 
        score >= 0.55
    )

    reason = "GOOD_QUALITY" if is_sufficient else ("LOW_WORD_COUNT" if word_count < 10 else "GARBLED_OR_NONPRINTABLE_TEXT")

    return {
        "is_sufficient": is_sufficient,
        "quality_score": round(score, 2),
        "word_count": word_count,
        "printable_ratio": round(printable_ratio, 2),
        "reason": reason
    }

def preprocess_image_for_ocr(img: Image.Image) -> Image.Image:
    """Enhances image contrast and binarization for low-quality scanned documents."""
    try:
        from PIL import ImageEnhance, ImageOps
        gray = img.convert("L")
        enhancer = ImageEnhance.Contrast(gray)
        enhanced = enhancer.enhance(1.8)
        auto_leveled = ImageOps.autocontrast(enhanced)
        return auto_leveled.convert("RGB")
    except Exception:
        return img

def _run_ocr_on_pil_image(img: Image.Image) -> Tuple[str, str]:
    """Runs available OCR engine (Tesseract or RapidOCR) on a PIL Image with image preprocessing fallback."""
    images_to_try = [img, preprocess_image_for_ocr(img)]
    
    for attempt_img in images_to_try:
        # Option 1: Pytesseract if binary is configured
        if is_tesseract_installed():
            try:
                txt = pytesseract.image_to_string(attempt_img)
                quality = evaluate_text_quality(txt)
                if quality["is_sufficient"] or quality["word_count"] > 5:
                    return txt.strip(), "Tesseract OCR"
            except Exception:
                pass

        # Option 2: RapidOCR (Zero-config ONNX model)
        if _rapidocr_available and _rapidocr_engine is not None:
            try:
                np_img = np.array(attempt_img.convert("RGB"))
                results, _ = _rapidocr_engine(np_img)
                if results:
                    lines = [line[1] for line in results if line and len(line) > 1 and line[1].strip()]
                    ocr_text = "\n".join(lines)
                    quality = evaluate_text_quality(ocr_text)
                    if quality["is_sufficient"] or quality["word_count"] > 5:
                        return ocr_text.strip(), "RapidOCR Engine (ONNX)"
            except Exception:
                pass

    return "", "No OCR Engine Available"

def extract_text_from_file(
    file_path: str,
    file_type: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """
    Extracts text from file.
    Returns Tuple[extracted_text, ocr_engine_used].
    """
    file_type = file_type.lower()
    
    if file_type == 'pdf':
        return _extract_from_pdf(file_path, progress_callback)
    elif file_type in ['png', 'jpg', 'jpeg', 'bmp', 'tiff']:
        return _extract_from_image(file_path, progress_callback)
    elif file_type in ['csv', 'tsv']:
        return _extract_from_csv(file_path, progress_callback)
    elif file_type in ['xlsx', 'xls', 'xltx', 'xlsm']:
        return _extract_from_excel(file_path, progress_callback)
    elif file_type in ['msg', 'eml']:
        if file_type == 'eml':
            return _extract_from_eml(file_path, progress_callback)
        return _extract_from_msg(file_path, progress_callback)
    elif file_type in ['docx', 'doc']:
        return _extract_from_docx(file_path, progress_callback)

    elif file_type in ['html', 'htm', 'xhtml']:
        return _extract_from_html(file_path, progress_callback)
    elif file_type in ['zip', 'tar', 'gz', 'tgz']:
        return _extract_from_archive(file_path, progress_callback)
    elif file_type in ['wav', 'mp3', 'm4a', 'mp4', 'avi', 'mov', 'mkv', 'flac', 'ogg']:
        return _extract_from_media(file_path, progress_callback)
    elif file_type in ['txt', 'log', 'md', 'json', 'xml']:
        return _extract_from_text(file_path, progress_callback)
    else:
        return _extract_fallback(file_path)

def _extract_from_html(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text and metadata from HTML web captures and SingleFile archives."""
    if progress_callback:
        progress_callback(0.5, "Parsing HTML singlefile capture...")

    content = ""
    encodings = ['utf-8', 'iso-8859-1', 'cp1252', 'latin-1']
    for enc in encodings:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                content = f.read()
            break
        except UnicodeDecodeError:
            continue

    if not content:
        return "[HTML Encoding Error: Unable to read file]", "Error"

    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "svg", "noscript"]):
            script.extract()

        title = soup.title.string.strip() if soup.title and soup.title.string else "Untitled Page"
        
        # Extract meta tags
        meta_info = []
        for meta in soup.find_all("meta"):
            name = meta.get("name", "") or meta.get("property", "")
            val = meta.get("content", "")
            if name and val:
                meta_info.append(f"{name}: {val}")

        text = soup.get_text(separator='\n')
        # Clean blank lines
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        clean_text = '\n'.join(chunk for chunk in chunks if chunk)

        header_lines = [
            f"=== 🌐 SingleFile HTML Web Capture: {title} ===",
            f"Source File: {os.path.basename(file_path)}",
            f"Metadata Tags ({len(meta_info)}): {', '.join(meta_info[:5])}" if meta_info else "No Meta Tags",
            "=" * 50,
            "\n"
        ]

        if progress_callback:
            progress_callback(1.0, "HTML Extraction Complete.")

        return "\n".join(header_lines) + clean_text, "HTML SingleFile Parser (BeautifulSoup4)"

    except Exception:
        # Regex Fallback
        clean_text = re.sub(r'<script.*?>.*?</script>', '', content, flags=re.DOTALL | re.IGNORECASE)
        clean_text = re.sub(r'<style.*?>.*?</style>', '', clean_text, flags=re.DOTALL | re.IGNORECASE)
        clean_text = re.sub(r'<.*?>', ' ', clean_text)
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        return clean_text, "HTML Regex Parser (Fallback)"

def _extract_from_docx(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text and tables from Word (.docx) documents."""
    if progress_callback:
        progress_callback(0.5, "Reading Word Document...")

    try:
        import docx
        doc = docx.Document(file_path)
        
        full_text = []
        for para in doc.paragraphs:
            if para.text.strip():
                full_text.append(para.text.strip())

        # Extract Tables
        if doc.tables:
            full_text.append("\n--- Tables Ingested ---")
            for t_idx, table in enumerate(doc.tables):
                full_text.append(f"[Table #{t_idx+1}]")
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells]
                    full_text.append(" | ".join(row_data))

        extracted = "\n".join(full_text)
        if progress_callback:
            progress_callback(1.0, "DOCX Ingestion Complete.")

        return extracted if extracted.strip() else "[Empty Word Document]", "python-docx Engine"

    except Exception as e:
        return f"[DOCX Parsing Error: {str(e)}]", "Error"

def _extract_from_excel(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text and worksheet structure from Excel (.xlsx/.xls) files."""
    if progress_callback:
        progress_callback(0.5, "Reading Excel Workbook...")

    try:
        excel_file = pd.ExcelFile(file_path)
        sheet_names = excel_file.sheet_names

        lines = [
            f"=== 📊 Excel Workbook Summary: {os.path.basename(file_path)} ===",
            f"Total Worksheets ({len(sheet_names)}): {', '.join(sheet_names)}"
        ]

        for sheet in sheet_names:
            df = pd.read_excel(excel_file, sheet_name=sheet)
            lines.append(f"\n--- Worksheet: '{sheet}' (Rows: {len(df)}, Cols: {len(df.columns)}) ---")
            lines.append(f"Columns: {list(df.columns)}")
            lines.append(df.head(30).to_string(index=False))

        if progress_callback:
            progress_callback(1.0, "Excel Ingestion Complete.")

        return "\n".join(lines), "Excel Workbook Data Engine (pandas/openpyxl)"

    except Exception as e:
        return f"[Excel Parsing Error: {str(e)}]", "Error"

def _extract_from_archive(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts file list and metadata from ZIP/TAR archive containers."""
    if progress_callback:
        progress_callback(0.5, "Inspecting Archive Container...")

    fname = os.path.basename(file_path)
    ext = os.path.splitext(fname)[1].lower()

    lines = [
        f"=== 📦 Archive Container Ledger: {fname} ===",
        f"File Size: {os.path.getsize(file_path):,} bytes"
    ]

    try:
        if ext == '.zip':
            import zipfile
            with zipfile.ZipFile(file_path, 'r') as zf:
                info_list = zf.infolist()
                lines.append(f"Total Enclosed Files: {len(info_list)}")
                lines.append("\n--- Enclosed Items Ledger ---")
                for info in info_list[:50]:
                    lines.append(f"• {info.filename} | Size: {info.file_size:,} bytes | Compressed: {info.compress_size:,} bytes")
                if len(info_list) > 50:
                    lines.append(f"... and {len(info_list) - 50} more items.")
            engine = "ZIP Container Engine"

        else:
            import tarfile
            with tarfile.open(file_path, 'r:*') as tf:
                members = tf.getmembers()
                lines.append(f"Total Enclosed Files: {len(members)}")
                lines.append("\n--- Enclosed Items Ledger ---")
                for m in members[:50]:
                    lines.append(f"• {m.name} | Size: {m.size:,} bytes")
                if len(members) > 50:
                    lines.append(f"... and {len(members) - 50} more items.")
            engine = "TAR Archive Engine"

        if progress_callback:
            progress_callback(1.0, "Archive Ingestion Complete.")

        return "\n".join(lines), engine

    except Exception as e:
        return f"[Archive Inspection Error: {str(e)}]", "Archive Error"

def _extract_from_msg(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts email headers, body, and attachment metadata from Outlook .msg files."""
    if progress_callback:
        progress_callback(0.5, "Parsing Outlook .msg email...")

    try:
        import extract_msg
        msg = extract_msg.Message(file_path)
        
        subj = msg.subject or "No Subject"
        sender = msg.sender or "Unknown Sender"
        to_recip = msg.to or "Unknown Recipient"
        cc_recip = msg.cc or ""
        date_str = str(msg.date) if msg.date else ""
        body = msg.body or "[Empty Email Body]"

        attachments = [att.longFilename or att.shortFilename for att in msg.attachments if att]
        att_str = ", ".join(attachments) if attachments else "None"

        header_lines = [
            f"=== ✉️ Outlook Email Forensic Ledger ===",
            f"Subject: {subj}",
            f"From: {sender}",
            f"To: {to_recip}" + (f" | CC: {cc_recip}" if cc_recip else ""),
            f"Sent Date: {date_str}",
            f"Attachments ({len(attachments)}): {att_str}",
            "=" * 50,
            "\n--- Email Body Text ---\n"
        ]

        if progress_callback:
            progress_callback(1.0, "MSG Email Parsing Complete.")

        return "\n".join(header_lines) + body, "Outlook MSG Email Engine (extract_msg)"

    except Exception as e:
        return f"[MSG Email Parsing Error: {str(e)}]", "MSG Error"

def _extract_from_eml(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts email headers, body, and attachment metadata from .eml files."""
    if progress_callback:
        progress_callback(0.5, "Parsing EML email...")

    try:
        import email
        from email import policy
        from email.parser import BytesParser

        with open(file_path, 'rb') as fp:
            msg = BytesParser(policy=policy.default).parse(fp)

        subj = str(msg['subject'] or "No Subject")
        sender = str(msg['from'] or "Unknown Sender")
        to_recip = str(msg['to'] or "Unknown Recipient")
        cc_recip = str(msg['cc'] or "")
        date_str = str(msg['date'] or "")

        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                cdisp = str(part.get('Content-Disposition'))
                if ctype == 'text/plain' and 'attachment' not in cdisp:
                    body = part.get_content()
                    break
                elif ctype == 'text/html' and not body and 'attachment' not in cdisp:
                    html_content = part.get_content()
                    try:
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(html_content, 'html.parser')
                        body = soup.get_text(separator='\n')
                    except Exception:
                        body = html_content
        else:
            try:
                body = msg.get_content()
            except Exception:
                body = str(msg.get_payload())

        attachments = []
        for part in msg.walk():
            if part.get_content_maintype() == 'multipart':
                continue
            filename = part.get_filename()
            if filename:
                attachments.append(filename)

        att_str = ", ".join(attachments) if attachments else "None"

        header_lines = [
            f"=== ✉️ EML Email Forensic Ledger ===",
            f"Subject: {subj}",
            f"From: {sender}",
            f"To: {to_recip}" + (f" | CC: {cc_recip}" if cc_recip else ""),
            f"Sent Date: {date_str}",
            f"Attachments ({len(attachments)}): {att_str}",
            "=" * 50,
            "\n--- Email Body Text ---\n"
        ]

        if progress_callback:
            progress_callback(1.0, "EML Email Parsing Complete.")

        return "\n".join(header_lines) + (body or "[Empty Email Body]"), "EML Email Engine (python email)"

    except Exception as e:
        return f"[EML Email Parsing Error: {str(e)}]", "EML Error"

def itemization_email_communications(file_path: str, file_type: str, full_extracted_text: str) -> List[Dict[str, Any]]:
    """
    Parses email files (.eml, .msg) or email body text into itemized communication turns.
    Each itemized communication captures timepoint, sender, recipients, subject, and content.
    """
    turns = []
    
    # Check if file is EML or MSG
    if file_type == 'eml':
        try:
            import email
            from email import policy
            from email.parser import BytesParser
            with open(file_path, 'rb') as fp:
                msg = BytesParser(policy=policy.default).parse(fp)
            
            subj = str(msg['subject'] or "No Subject")
            sender = str(msg['from'] or "Unknown Sender")
            recips = str(msg['to'] or "") + (f" (CC: {msg['cc']})" if msg['cc'] else "")
            date_str = str(msg['date'] or "")
            
            # Extract plain body
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == 'text/plain' and 'attachment' not in str(part.get('Content-Disposition')):
                        body = part.get_content()
                        break
            else:
                body = msg.get_content()
            
            turns.append({
                "comm_type": "email_turn",
                "timestamp": date_str,
                "sender": sender,
                "recipients": recips,
                "subject": subj,
                "content": (body or "").strip(),
                "attachment_names": ""
            })
        except Exception:
            pass

    elif file_type == 'msg':
        try:
            import extract_msg
            msg = extract_msg.Message(file_path)
            subj = msg.subject or "No Subject"
            sender = msg.sender or "Unknown Sender"
            recips = (msg.to or "") + (f" (CC: {msg.cc})" if msg.cc else "")
            date_str = str(msg.date) if msg.date else ""
            body = msg.body or ""
            attachments = [att.longFilename or att.shortFilename for att in msg.attachments if att]
            
            turns.append({
                "comm_type": "email_turn",
                "timestamp": date_str,
                "sender": sender,
                "recipients": recips,
                "subject": subj,
                "content": body.strip(),
                "attachment_names": ", ".join(attachments)
            })
        except Exception:
            pass

    # Secondary split for reply threads in text ("From: ...", "Sent: ...", "Date: ...")
    if not turns and full_extracted_text:
        splits = re.split(r'\n(?=From:|Von:|Sender:|Date:|Datum:|Sent:)', full_extracted_text, flags=re.IGNORECASE)
        for chunk in splits:
            if not chunk.strip():
                continue
            s_match = re.search(r'(?:From|Von|Sender):\s*([^\n]+)', chunk, re.IGNORECASE)
            d_match = re.search(r'(?:Date|Datum|Sent):\s*([^\n]+)', chunk, re.IGNORECASE)
            sub_match = re.search(r'(?:Subject|Betreff):\s*([^\n]+)', chunk, re.IGNORECASE)
            to_match = re.search(r'(?:To|An):\s*([^\n]+)', chunk, re.IGNORECASE)
            
            turns.append({
                "comm_type": "email_turn",
                "timestamp": d_match.group(1).strip() if d_match else "",
                "sender": s_match.group(1).strip() if s_match else "Unknown",
                "recipients": to_match.group(1).strip() if to_match else "",
                "subject": sub_match.group(1).strip() if sub_match else "Email Turn",
                "content": chunk.strip(),
                "attachment_names": ""
            })

    if not turns and full_extracted_text.strip():
        turns.append({
            "comm_type": "email_turn",
            "timestamp": "",
            "sender": "Unknown Sender",
            "recipients": "",
            "subject": "Document Communication",
            "content": full_extracted_text.strip(),
            "attachment_names": ""
        })

    return turns



def _extract_from_pdf(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text from PDF using PyMuPDF direct text, falling back to RapidOCR/Tesseract if scanned."""
    text_content = []
    used_engines = set()

    try:
        doc = fitz.open(file_path)
        total_pages = len(doc)
        
        for i, page in enumerate(doc):
            if progress_callback:
                progress_callback(float(i + 1) / max(total_pages, 1), f"Extracting PDF page {i+1}/{total_pages}...")
            
            page_text = page.get_text("text")
            quality = evaluate_text_quality(page_text)
            
            if page_text and quality["is_sufficient"]:
                text_content.append(f"--- Page {i+1} ---\n" + page_text.strip())
                used_engines.add("PyMuPDF Direct Text")
            else:
                # Direct text was empty or garbled -> force rendering & OCR fallback!
                pix = page.get_pixmap(dpi=200)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                
                ocr_text, engine_name = _run_ocr_on_pil_image(img)
                ocr_quality = evaluate_text_quality(ocr_text)
                
                if ocr_text.strip() and (ocr_quality["is_sufficient"] or ocr_quality["word_count"] > 5):
                    text_content.append(f"--- Page {i+1} (OCR) ---\n" + ocr_text.strip())
                    used_engines.add(engine_name)
                elif page_text and page_text.strip():
                    text_content.append(f"--- Page {i+1} (Low-Confidence Text) ---\n" + page_text.strip())
                    used_engines.add("PyMuPDF (Low-Confidence Text)")
                else:
                    text_content.append(f"--- Page {i+1} ---\n[Scanned Page - Extraction / OCR Unreadable]")
                    used_engines.add("UNREADABLE_SCANNED_DOCUMENT")
        
        doc.close()
        
        full_text = "\n\n".join(text_content)
        engine_str = " + ".join(sorted(list(used_engines))) if used_engines else "PyMuPDF"
        
        if not full_text.strip():
            full_text = "[Empty or non-extractable PDF document]"

        return full_text, engine_str

    except Exception as e:
        # Fallback to pdfplumber
        try:
            with pdfplumber.open(file_path) as pdf:
                total_pages = len(pdf.pages)
                for i, page in enumerate(pdf.pages):
                    if progress_callback:
                        progress_callback(float(i + 1) / max(total_pages, 1), f"Fallback parsing page {i+1}/{total_pages}...")
                    t = page.extract_text()
                    if t and len(t.strip()) > 5:
                        text_content.append(f"--- Page {i+1} ---\n" + t.strip())
            full_text = "\n\n".join(text_content)
            return (full_text if full_text.strip() else "[No text extracted]", "pdfplumber Direct Text")
        except Exception as ex:
            return f"[PDF Parsing Error: {str(e)} / {str(ex)}]", "Error"

def _extract_from_image(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text from scanned PNG/JPG using available OCR engine."""
    if progress_callback:
        progress_callback(0.5, "Executing OCR on Image...")

    try:
        img = Image.open(file_path)
        ocr_text, engine_used = _run_ocr_on_pil_image(img)
        
        if progress_callback:
            progress_callback(1.0, "OCR Extraction Complete.")
        
        if ocr_text.strip():
            return ocr_text.strip(), engine_used
        else:
            return "[OCR completed: No text detected in image]", engine_used
    except Exception as e:
        return f"[Image OCR Error: {str(e)}]", "OCR Failed"

def _extract_from_csv(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text and structure from CSV/TSV files with multi-delimiter and multi-encoding detection."""
    if progress_callback:
        progress_callback(0.5, "Reading CSV dataset...")

    encodings = ['utf-8', 'iso-8859-1', 'cp1252', 'latin-1']
    delimiters = [None, ',', ';', '\t', '|']

    df = None
    used_enc = 'utf-8'

    for enc in encodings:
        for sep in delimiters:
            try:
                if sep is None:
                    df = pd.read_csv(file_path, encoding=enc, sep=None, engine='python')
                else:
                    df = pd.read_csv(file_path, encoding=enc, sep=sep)
                if df is not None and len(df.columns) >= 1:
                    used_enc = enc
                    break
            except Exception:
                continue
        if df is not None:
            break

    if df is not None:
        summary_lines = [
            f"=== CSV/Tabular Dataset Summary: {os.path.basename(file_path)} ===",
            f"Total Records: {len(df)} | Columns ({len(df.columns)}): {list(df.columns)}",
            f"Encoding: {used_enc}",
            "\n--- Preview (First 50 Rows) ---",
            df.head(50).to_string(index=False)
        ]
        if progress_callback:
            progress_callback(1.0, "CSV Ingestion Complete.")
        return "\n".join(summary_lines), f"CSV Data Engine ({used_enc})"
    else:
        return _extract_from_text(file_path, progress_callback)

def _extract_from_text(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts text from plain text files with WhatsApp export detection."""
    if progress_callback:
        progress_callback(0.5, "Reading text file...")

    content = ""
    used_enc = ""

    encodings = ['utf-8', 'iso-8859-1', 'cp1252', 'latin-1']
    for enc in encodings:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                content = f.read()
            used_enc = enc
            break
        except UnicodeDecodeError:
            continue

    if not content:
        return "[Text Encoding Error: Unable to read file with standard encodings]", "Error"

    # Check for WhatsApp Chat Export signature patterns
    # Format 1: [15.02.26, 14:30:10] John Doe: Hello
    # Format 2: 15/02/2026, 14:30 - John Doe: Hello
    # Format 3: 15.02.2026, 14:30 - John Doe: Hello
    whatsapp_pattern_1 = re.findall(r'\[(\d{1,2}[\.\/]\d{1,2}[\.\/]\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?)\]\s+([^:]+):', content)
    whatsapp_pattern_2 = re.findall(r'(\d{1,2}[\.\/]\d{1,2}[\.\/]\d{2,4}),?\s+(\d{1,2}:\d{2})\s+-\s+([^:]+):', content)
    
    matches = whatsapp_pattern_1 or whatsapp_pattern_2

    if len(matches) >= 3:
        # WhatsApp Chat Export detected!
        senders = {}
        dates = set()
        media_count = len(re.findall(r'Medien ausgeschlossen|Media omitted|<attached:', content, re.IGNORECASE))

        for date_str, time_str, sender_name in matches:
            senders[sender_name.strip()] = senders.get(sender_name.strip(), 0) + 1
            dates.add(date_str)

        sorted_dates = sorted(list(dates))
        date_range = f"{sorted_dates[0]} to {sorted_dates[-1]}" if sorted_dates else "Unknown"

        sender_summary = ", ".join([f"{k} ({v} msgs)" for k, v in senders.items()])

        wa_header = [
            f"=== 💬 WhatsApp Chat Forensic Transcript Summary ===",
            f"File: {os.path.basename(file_path)}",
            f"Total Messages Parsed: {len(matches)}",
            f"Active Participants: {len(senders)} ({sender_summary})",
            f"Timeline Range: {date_range}",
            f"Media Attachments Referenced: {media_count}",
            "=" * 50,
            "\n"
        ]

        if progress_callback:
            progress_callback(1.0, "WhatsApp Transcript Parsed.")
        
        return "\n".join(wa_header) + content, "WhatsApp Forensic Chat Engine"

    if progress_callback:
        progress_callback(1.0, "Reading Complete.")

    return content, f"Raw Text Ingestion ({used_enc})"

def _extract_from_media(
    file_path: str,
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Tuple[str, str]:
    """Extracts forensic metadata and optional transcript from Audio/Video media files."""
    if progress_callback:
        progress_callback(0.3, "Analyzing Audio/Video forensic metadata...")

    fname = os.path.basename(file_path)
    fsize = os.path.getsize(file_path)
    ext = os.path.splitext(fname)[1].lower()

    # Calculate SHA256 Hash
    with open(file_path, "rb") as f:
        media_bytes = f.read()
    sha256 = hashlib.sha256(media_bytes).hexdigest()

    meta_lines = [
        f"=== 🎵 Audio/Video Media Forensic Ledger ===",
        f"Filename: {fname}",
        f"File Type: {ext.lstrip('.').upper()} Container",
        f"File Size: {fsize:,} bytes ({fsize / (1024*1024):.2f} MB)",
        f"SHA-256 Hash: {sha256}",
        f"Ingestion Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    ]

    # Inspect WAV headers if standard WAV audio
    if ext == '.wav':
        try:
            import wave
            with wave.open(file_path, 'rb') as wf:
                channels = wf.getnchannels()
                framerate = wf.getframerate()
                nframes = wf.getnframes()
                duration_sec = nframes / float(framerate)
                meta_lines.append(f"Channels: {channels} ({'Stereo' if channels==2 else 'Mono'})")
                meta_lines.append(f"Sample Rate: {framerate} Hz")
                meta_lines.append(f"Duration: {duration_sec:.2f} seconds ({int(duration_sec//60)}m {int(duration_sec%60)}s)")
        except Exception:
            pass

    meta_lines.append("=" * 50)
    meta_lines.append("\n--- Forensic Transcript Status ---")
    meta_lines.append("[Local-First Speech-to-Text Status: Standard Media Ingestion (Hash & Container Verified)]")
    meta_lines.append("To enable full audio/video transcription, configure local 'faster-whisper' or API key in sidebar settings.")

    if progress_callback:
        progress_callback(1.0, "Media Ingestion Complete.")

    return "\n".join(meta_lines), "Media Forensic Engine"

def _extract_fallback(file_path: str) -> Tuple[str, str]:
    """Fallback handler for unsupported file types."""
    return f"[Binary file uploaded: {os.path.basename(file_path)}. Extracted plain metadata only.]", "Binary Metadata"

