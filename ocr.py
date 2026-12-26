import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pypdfium2 as pdfium
import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def read_text(path):
    if Path(path).suffix == ".pdf":
        pdf = pdfium.PdfDocument(path)
        images = [page.render(scale=300 / 72).to_pil() for page in pdf]
        pdf.close()
    else:
        images = [Image.open(path)]
    return "\n".join(pytesseract.image_to_string(image) for image in images)


def find_numbers(text):
    numbers = set()
    for token in re.findall(r"\d[\d.,]*", text):
        token = token.rstrip(".,")
        if re.search(r",\d{2}$", token):   # European style: 1.234,56
            token = token.replace(".", "").replace(",", ".")
        else:                              # 1,234.56
            token = token.replace(",", "")
        try:
            numbers.add(Decimal(token))
        except InvalidOperation:
            pass
    return numbers


def check_amounts(path, data):
    try:
        numbers = find_numbers(read_text(path))
    except Exception as error:
        print(f"OCR failed: {error}")
        return ["OCR could not read this file. Check the amounts by hand."]

    messages = []
    for field in ("subtotal", "tax", "total"):
        value = data.get(field)
        if value is not None and Decimal(str(value)) not in numbers:
            messages.append(f"OCR could not confirm the {field}: {value}")
    return messages