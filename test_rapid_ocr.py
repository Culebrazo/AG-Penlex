import glob
import os
import pymupdf as fitz
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

engine = RapidOCR()
pdf_files = glob.glob('storage/*.pdf')

print(f"Testing RapidOCR on {len(pdf_files)} PDF files in storage/...")

for fpath in pdf_files[:10]:
    fname = os.path.basename(fpath)
    try:
        doc = fitz.open(fpath)
        page = doc[0]
        # Check direct text first
        direct_text = page.get_text("text").strip()
        
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        res, _ = engine(np.array(img))
        
        ocr_text = "\n".join([line[1] for line in (res or [])])
        
        print(f"\n================ {fname} ================")
        print(f"Direct Text Length: {len(direct_text)} chars")
        print(f"OCR Extracted ({len(ocr_text)} chars):")
        print(ocr_text[:300] if ocr_text else "[No text detected by OCR]")
    except Exception as e:
        print(f"Error on {fname}: {e}")
