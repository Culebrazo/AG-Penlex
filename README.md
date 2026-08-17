# 🛡️ DocVault — Document Forensic, Analysis & LLM Export Tool

**DocVault** is an open-source, offline-first tool for document ingestion, email turn itemization, OCR analysis, file renaming/rehashing, and fine-grained multilingual report generation (English, German, Spanish) for both human PDF briefs and LLM context windows.

---

## ✨ Features

- **📂 Project Workspaces**: Isolated workspaces for documents, communications, notes, and audit findings.
- **✉️ Email Turn Itemization**: Deep parsing of `.eml` and `.msg` email threads into timestamped, sender/recipient-indexed communication records.
- **🖼️ Image Viewer & Manual Description**: Interactive viewer and annotation prompt for low-confidence OCR pages, scanned exhibits, or screenshots.
- **✏️ Renamer & SHA-256 Rehasher**: Safely rename documents on disk and re-verify cryptographic SHA-256 hashes.
- **🚨 Automated Data Integrity Audit**: Scans for date paradoxes, missing annex references, OCR defects, and un-annotated scanned images.
- **🎯 Fine-Tuned Multilingual Exports (EN, DE, ES)**:
  - **Human PDF Reports**: Formal A4 PDF briefs with executive summaries, document ledgers, and itemized communication logs.
  - **LLM Long-Context Prompts**: Structured JSON or XML-tagged Markdown prompt context (with line anchor tokens `<anchor doc_id="10" line="001"/>`) for Gemini, ChatGPT, Claude, or local LLMs.
  - **Tabular Data Export**: CSV dataset bundles.

---

## 🚀 Quick Start (Local & VM Deployment)

### 1. Clone & Install Dependencies

```bash
git clone https://github.com/YOUR_USERNAME/DocVault.git
cd DocVault

# Install Python requirements
pip install -r requirements.txt
```

### 2. Run the Application

```bash
streamlit run app.py
```

The application will open in your browser at `http://localhost:8501`.

---

## 📜 License

MIT License — Free and Open Source Software (FOSS).
