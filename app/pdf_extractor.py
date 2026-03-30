"""
PDF Text Extraction Module
Uses PyMuPDF (fitz) for robust text extraction from ArXiv PDFs.
"""

import re
import fitz  # PyMuPDF


def extract_text_from_pdf(pdf_bytes: bytes) -> dict:
    """
    Extract text from PDF bytes.

    Returns:
        dict with keys: text (str), num_pages (int)
    """
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages_text: list[str] = []

        for page in doc:
            pages_text.append(page.get_text("text"))

        doc.close()

        raw_text = "\n\n".join(pages_text)
        cleaned = _clean_extracted_text(raw_text)

        return {"text": cleaned, "num_pages": len(pages_text)}

    except Exception as e:
        raise RuntimeError(f"PDF text extraction failed: {e}") from e


def _clean_extracted_text(raw: str) -> str:
    """Clean up raw PDF-extracted text."""
    text = raw

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove null bytes & form feeds
    text = text.replace("\x00", "").replace("\f", "\n\n")

    # Collapse runs of horizontal whitespace (keep newlines)
    text = re.sub(r"[^\S\n]+", " ", text)

    # Remove common ArXiv header stamps
    text = re.sub(
        r"arXiv:\d{4}\.\d{4,5}v?\d*\s*\[[\w.-]+\]\s*\d+\s*\w+\s*\d{4}",
        "",
        text,
        flags=re.I,
    )

    # Remove lone page numbers
    text = re.sub(r"^\s*\d+\s*$", "", text, flags=re.M)

    # Collapse multiple blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Trim to ~50 000 chars to fit AI context window
    max_len = 50_000
    if len(text) > max_len:
        ref_idx = re.search(r"\n\s*references\s*\n", text, re.I)
        if ref_idx and ref_idx.start() < max_len:
            text = text[: ref_idx.start()] + "\n\n[References section truncated]"
        else:
            text = text[:max_len] + "\n\n[Text truncated due to length]"

    return text.strip()
