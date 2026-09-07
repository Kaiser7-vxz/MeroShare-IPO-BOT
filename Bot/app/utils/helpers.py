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
