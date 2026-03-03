import pdfplumber
from parsers.kotak_parser import KotakParser
from parsers.icici_parser import ICICIParser


def detect_bank(pdf_path):

    with pdfplumber.open(pdf_path) as pdf:
        first_page = pdf.pages[0]
        text = first_page.extract_text()

    if not text:
        return None

    text_lower = text.lower()

    # ICICI identifiers
    if "icici bank limited" in text_lower:
        return "icici"

    if "www.icici.bank.in" in text_lower:
        return "icici"

    if "statement of transactions in saving account" in text_lower and "icici" in text_lower:
        return "icici"

    # Kotak identifiers
    if "kotak mahindra bank" in text_lower:
        return "kotak"

    if "kkbk" in text_lower:
        return "kotak"

    return None


def process_pdf(pdf_path):

    bank = detect_bank(pdf_path)

    if bank == "kotak":
        parser = KotakParser(pdf_path)
        df = parser.parse()
        return {
            "bank": "Kotak",
            "df": df,
            "confidence": 0.99
        }

    elif bank == "icici":
        parser = ICICIParser(pdf_path)
        df = parser.parse()
        return {
            "bank": "ICICI",
            "df": df,
            "confidence": 0.98
        }

    else:
        raise Exception("Unsupported bank")