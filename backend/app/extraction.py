"""PDF -> clean text -> overlapping passages."""
import io
import re
import unicodedata

from pypdf import PdfReader

PASSAGE_WORDS = 120
OVERLAP_WORDS = 30


def extract_pages(data: bytes) -> list[str]:
    """Return the cleaned text of each page. Raises on an unreadable PDF."""
    reader = PdfReader(io.BytesIO(data))
    return [clean_text(page.extract_text() or "") for page in reader.pages]


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)       # ligatures, odd spaces
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)  # re-join hyphenated words
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def split_passages(text: str, size: int = PASSAGE_WORDS,
                   overlap: int = OVERLAP_WORDS) -> list[str]:
    """Split into word windows; overlap keeps sentences on a boundary findable."""
    words = text.split()
    passages, start = [], 0
    while start < len(words):
        passages.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return passages
