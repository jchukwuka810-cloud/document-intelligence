import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()
client = genai.Client()

MODELS = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

image_path = next(Path("uploads").glob("*.png"))
contents = [
    types.Part.from_bytes(data=image_path.read_bytes(), mime_type="image/png"),
    "Extract vendor, receipt_number, date (YYYY-MM-DD), currency, "
    "line_items, subtotal, tax and total from this receipt. "
    "Copy the figures exactly as printed. Use null if something is missing.",
]
config = types.GenerateContentConfig(response_mime_type="application/json")


def extract():
    for attempt in range(3):
        for model in MODELS:
            try:
                print(f"Trying {model}...")
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                return response.text
            except errors.APIError as error:
                if error.code not in (404, 429, 500, 503):
                    raise  # a different problem, so show it
                print(f"  Not available ({error.code})")
        if attempt < 2:
            print("Waiting 30 seconds before trying again...")
            time.sleep(30)
    return None


result = extract()
print(result or "Gemini is still unavailable. Try again later.")