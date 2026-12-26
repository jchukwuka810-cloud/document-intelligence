import json
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from google import genai
from google.genai import errors, types

MODELS = ["gemini-3.8-flash", "gemini-3.6-flash",
          "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]

MIME_TYPES = {".pdf": "application/pdf", ".png": "image/png",
              ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}

PROMPT = """Extract data from this invoice or receipt. Return JSON with:
document_type ("invoice" or "receipt"), vendor, invoice_number (or receipt number),
date (YYYY-MM-DD), currency (NGN, USD, GBP or EUR),
category (one of: Office Supplies, Utilities, Travel, Food, Equipment,
Rent, Professional Services, Other),
line_items (list of description, quantity, unit_price, amount),
subtotal, tax, total.
Return money and quantities as plain numbers, with a dot as the decimal point
and no commas or symbols. Copy the printed figures, even if the maths is wrong.
Use null for anything missing. Do not guess."""


def ask_gemini(path):
    client = genai.Client()
    file = Path(path)
    contents = [
        types.Part.from_bytes(data=file.read_bytes(),
                              mime_type=MIME_TYPES[file.suffix]),
        PROMPT,
    ]
    config = types.GenerateContentConfig(response_mime_type="application/json")

    for attempt in range(2):
        for model in MODELS:
            try:
                response = client.models.generate_content(
                    model=model, contents=contents, config=config)
                return json.loads(response.text, parse_float=Decimal)
            except errors.APIError as error:
                if error.code not in (404, 429, 500, 503):
                    raise
        if attempt == 0:
            time.sleep(10)
    return None


def to_number(value):
    try:
        return Decimal(str(value)) if value is not None else None
    except InvalidOperation:
        return None


def to_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None