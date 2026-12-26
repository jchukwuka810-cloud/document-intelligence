# Document Intelligence System

An invoice and receipt checker for small businesses. It reads each document, flags mistakes, lets a person approve it and summarises expenses.

## Features
- Intake by upload, watched folder or email
- Data extraction with Gemini, cross-checked with Tesseract OCR
- Flags for missing details, wrong totals, unusual VAT and possible duplicates
- Review and approval screen
- Monthly summaries by category and vendor, with CSV export
- Email alerts and a monthly report through n8n
- NGN, USD, GBP and EUR (totalled separately, no conversion)

## Built with
Python, FastAPI, PostgreSQL, Tesseract, Gemini and n8n.

## Setup (Windows)
1. Install Python, PostgreSQL, Tesseract (in `C:\Program Files\Tesseract-OCR`), Node.js 24 and n8n 2.x.
2. Create a database called `document_intelligence` and run `schema.sql` in it.
3. In the project folder, run:

```
python -m venv .venv
.\.venv\Scripts\python -m pip install "fastapi[standard]" "psycopg[binary]" python-dotenv google-genai pytesseract pillow pypdfium2
```

4. Create a `.env` file:

```
DB_PASSWORD=
GEMINI_API_KEY=
APP_USER=
APP_PASSWORD=
```

5. Double-click `start.bat`, then open http://127.0.0.1:8000/review.

The n8n workflows are set up separately inside n8n.

## Backup
Run `.\.venv\Scripts\python backup.py`. Backups are saved in `document-backups` in your user folder.

## Current limits
- Runs on one computer with one shared login.
- Use sample documents only on Gemini's free tier, because Google may use that data to improve its products.
- Not yet deployed online.
