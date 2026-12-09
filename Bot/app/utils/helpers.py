import re
from typing import Optional


def parse_currency_to_float(val: Optional[str]) -> Optional[float]:
    """Clean currency string and convert to float."""
    if val is None:
        return None
    try:
        cleaned = re.sub(r"[^0-9.\-]", "", str(val))
        if cleaned == "" or cleaned == ".":
            return None
        return float(cleaned)
    except Exception:
        return None


def calculate_expected_amount(kitta: int, price_per_kitta: float) -> float:
    """Calculate exact expected IPO amount."""
    return round(float(kitta) * float(price_per_kitta), 2)


def match_ipo_name(query: Optional[str], full_title: str) -> bool:
    """
    Check if full_title matches query.
    If query is None or empty, returns True.
    Matches case-insensitively and allows partial word matching.
    For example: 'Beni Hydropower' matches 'Beni Hydropower Project Limited - For General Public (BENI)'
    """
    if not query or not query.strip():
        return True

    clean_query = query.strip().lower()
    clean_title = full_title.strip().lower()

    if clean_query in clean_title:
        return True

    # Check if all words in query exist in title
    query_tokens = [t for t in re.split(r"\s+", clean_query) if len(t) > 1]
    if query_tokens and all(token in clean_title for token in query_tokens):
        return True

    return False


def extract_ipo_identity(raw_text: str, button_text: str = "") -> str:
    """
    Extract a clean IPO/company name from an ASBA listing item's inner text,
    stripping trailing action button labels (e.g. 'Apply', 'Edit').
    """
    if not raw_text:
        return ""

    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    btn_clean = button_text.strip().lower()

    if btn_clean and lines and lines[-1].lower() == btn_clean:
        lines = lines[:-1]

    if not lines:
        return ""

    candidate = lines[0]
    if btn_clean and candidate.lower().endswith(btn_clean):
        stripped = candidate[: len(candidate) - len(btn_clean)].strip(" -|:\t")
        if stripped:
            candidate = stripped

    # Strip MeroShare ASBA issue-group/ticker suffixes (e.g. "- For General Public (HPHL)")
    # so the extracted company name reliably matches the Application Details confirmation view.
    candidate = re.sub(r"\s+-\s+for\s+.*$", "", candidate, flags=re.IGNORECASE).strip()
    candidate = re.sub(r"\s*\([A-Za-z0-9._-]{1,12}\)\s*$", "", candidate).strip()

    return " ".join(candidate.split())[:120]
