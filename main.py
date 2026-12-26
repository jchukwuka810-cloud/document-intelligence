import hashlib
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile

from extraction import ask_gemini, to_date, to_number
from ocr import check_amounts
from review import create_router
from summary import create_summary_router
from validation import validate_document

load_dotenv()

app = FastAPI(title="Document Intelligence System")

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_TYPES = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_SIZE = 10 * 1024 * 1024  # 10 MB


def get_connection():
    return psycopg.connect(
        host="localhost", port=5432, dbname="document_intelligence",
        user="postgres", password=os.getenv("DB_PASSWORD"),
    )


@app.get("/")
def home():
    return {"message": "Document Intelligence System is running"}


@app.post("/upload")
def upload_document(file: UploadFile):
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_TYPES:
        raise HTTPException(400, "Only PDF, JPG and PNG files are allowed")

    content = file.file.read(MAX_SIZE + 1)
    if not content:
        raise HTTPException(400, "The file is empty")
    if len(content) > MAX_SIZE:
        raise HTTPException(400, "The file is larger than 10 MB")

    file_hash = hashlib.sha256(content).hexdigest()
    file_path = UPLOAD_DIR / f"{file_hash}{extension}"

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM documents WHERE file_hash = %s", (file_hash,)
        ).fetchone()
        if existing:
            raise HTTPException(409, f"Already uploaded as document {existing[0]}")

        file_path.write_bytes(content)
        row = conn.execute(
            """INSERT INTO documents (file_name, file_path, file_hash)
               VALUES (%s, %s, %s) RETURNING id""",
            (file.filename, str(file_path), file_hash),
        ).fetchone()

    return {"document_id": row[0], "file_name": file.filename, "status": "uploaded"}


@app.post("/documents/{document_id}/extract")
def extract_document(document_id: int):
    with get_connection() as conn:
        document = conn.execute(
            "SELECT file_path, status FROM documents WHERE id = %s",
            (document_id,),
        ).fetchone()
    if not document:
        raise HTTPException(404, "Document not found")
    if document[1] == "approved":
        raise HTTPException(409, "This document is already approved")

    data = ask_gemini(document[0])
    if data is None:
        raise HTTPException(503, "Gemini is busy. Your file is saved, try later.")

    doc_type = data.get("document_type")
    currency = data.get("currency")
    flags = check_amounts(document[0], data)

    with get_connection() as conn:
        # 1. Vendor
        vendor_id = None
        if data.get("vendor"):
            vendor = conn.execute(
                "SELECT id FROM vendors WHERE lower(name) = lower(%s)",
                (data["vendor"],),
            ).fetchone()
            if not vendor:
                vendor = conn.execute(
                    "INSERT INTO vendors (name) VALUES (%s) RETURNING id",
                    (data["vendor"],),
                ).fetchone()
            vendor_id = vendor[0]

        # 2. Save the details
        conn.execute(
            """UPDATE documents SET vendor_id = %s, document_type = %s,
               invoice_number = %s, document_date = %s, currency = %s,
               subtotal = %s, tax = %s, total = %s, category = %s,
               status = 'needs_review' WHERE id = %s""",
            (
                vendor_id,
                doc_type if doc_type in ("invoice", "receipt") else None,
                data.get("invoice_number"),
                to_date(data.get("date")),
                currency if currency in ("NGN", "USD", "GBP", "EUR") else None,
                to_number(data.get("subtotal")),
                to_number(data.get("tax")),
                to_number(data.get("total")),
                data.get("category"),
                document_id,
            ),
        )

        conn.execute("DELETE FROM line_items WHERE document_id = %s", (document_id,))
        for item in data.get("line_items") or []:
            conn.execute(
                """INSERT INTO line_items
                   (document_id, description, quantity, unit_price, amount)
                   VALUES (%s, %s, %s, %s, %s)""",
                (document_id, item.get("description"),
                 to_number(item.get("quantity")),
                 to_number(item.get("unit_price")),
                 to_number(item.get("amount"))),
            )

        conn.execute(
            "DELETE FROM flags WHERE document_id = %s AND flag_type = 'ocr'",
            (document_id,),
        )
        for message in flags:
            conn.execute(
                "INSERT INTO flags (document_id, flag_type, message) "
                "VALUES (%s, 'ocr', %s)",
                (document_id, message),
            )

        # 3. Check the rules, only after the details are saved
        flags += validate_document(conn, document_id)

    return {"document_id": document_id, "status": "needs_review",
            "data": data, "flags": flags}


app.include_router(create_router(get_connection))
app.include_router(create_summary_router(get_connection))
from security import add_login

add_login(app)