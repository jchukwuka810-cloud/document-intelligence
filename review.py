from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from validation import validate_document


class Item(BaseModel):
    description: str | None = None
    quantity: Decimal | None = Field(None, max_digits=12, decimal_places=3)
    unit_price: Decimal | None = Field(None, max_digits=14, decimal_places=2)
    amount: Decimal | None = Field(None, max_digits=14, decimal_places=2)


class Correction(BaseModel):
    vendor: str | None = None
    invoice_number: str | None = None
    document_date: date | None = None
    currency: Literal["NGN", "USD", "GBP", "EUR"] | None = None
    category: str | None = None
    subtotal: Decimal | None = Field(None, max_digits=14, decimal_places=2)
    tax: Decimal | None = Field(None, max_digits=14, decimal_places=2)
    total: Decimal | None = Field(None, max_digits=14, decimal_places=2)
    line_items: list[Item] = []


def create_router(get_connection):
    router = APIRouter()

    def find(conn, document_id):
        row = conn.cursor(row_factory=dict_row).execute(
            """SELECT d.*, v.name AS vendor FROM documents d
               LEFT JOIN vendors v ON v.id = d.vendor_id WHERE d.id = %s""",
            (document_id,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        return row

    @router.get("/review")
    def review_page():
        return FileResponse("review.html")

    @router.get("/documents")
    def list_documents():
        with get_connection() as conn:
            return conn.cursor(row_factory=dict_row).execute(
                """SELECT d.id, d.file_name, d.status, d.currency, d.total,
                   v.name AS vendor,
                   (SELECT count(*) FROM flags f WHERE f.document_id = d.id) AS problems
                   FROM documents d LEFT JOIN vendors v ON v.id = d.vendor_id
                   ORDER BY d.id DESC"""
            ).fetchall()

    @router.get("/documents/{document_id}")
    def get_document(document_id: int):
        with get_connection() as conn:
            document = find(conn, document_id)
            cursor = conn.cursor(row_factory=dict_row)
            document["line_items"] = cursor.execute(
                """SELECT description, quantity, unit_price, amount
                   FROM line_items WHERE document_id = %s ORDER BY id""",
                (document_id,),
            ).fetchall()
            document["flags"] = [f["message"] for f in cursor.execute(
                "SELECT message FROM flags WHERE document_id = %s ORDER BY id",
                (document_id,),
            ).fetchall()]
        return document

    @router.get("/documents/{document_id}/file")
    def get_file(document_id: int):
        with get_connection() as conn:
            return FileResponse(find(conn, document_id)["file_path"])

    @router.put("/documents/{document_id}")
    def save_document(document_id: int, c: Correction):
        with get_connection() as conn:
            if find(conn, document_id)["status"] != "needs_review":
                raise HTTPException(409, "Only documents awaiting review can be edited")

            vendor_id = None
            name = (c.vendor or "").strip()
            if name:
                row = conn.execute(
                    "SELECT id FROM vendors WHERE lower(name) = lower(%s)", (name,)
                ).fetchone()
                if not row:
                    row = conn.execute(
                        "INSERT INTO vendors (name) VALUES (%s) RETURNING id", (name,)
                    ).fetchone()
                vendor_id = row[0]

            conn.execute(
                """UPDATE documents SET vendor_id=%s, invoice_number=%s,
                   document_date=%s, currency=%s, category=%s,
                   subtotal=%s, tax=%s, total=%s WHERE id=%s""",
                (vendor_id, c.invoice_number, c.document_date, c.currency,
                 c.category, c.subtotal, c.tax, c.total, document_id),
            )
            conn.execute("DELETE FROM line_items WHERE document_id = %s", (document_id,))
            for i in c.line_items:
                conn.execute(
                    """INSERT INTO line_items
                       (document_id, description, quantity, unit_price, amount)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (document_id, i.description, i.quantity, i.unit_price, i.amount),
                )
            # A person has now checked the figures, so OCR warnings no longer apply
            conn.execute(
                "DELETE FROM flags WHERE document_id = %s AND flag_type = 'ocr'",
                (document_id,),
            )
            validate_document(conn, document_id)
        return get_document(document_id)

    @router.post("/documents/{document_id}/approve")
    def approve_document(document_id: int):
        with get_connection() as conn:
            if find(conn, document_id)["status"] != "needs_review":
                raise HTTPException(409, "This document is not awaiting review")
            conn.execute(
                "UPDATE documents SET status = 'approved' WHERE id = %s",
                (document_id,),
            )
        return {"status": "approved"}

    return router
