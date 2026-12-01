import re
from typing import Dict, Any


def parse_reference_range(range_str: str) -> Dict[str, Any]:
    """Parses a reference range string into a structured representation.

    Supports ``12.0 - 16.0``, ``12.0 to 16.0``, ``< 200``, ``<= 200``,
    ``> 40``, ``>= 40`` and ``up to 200``.  A value is never invented: if the
    text cannot be parsed, the numeric bounds stay ``None``.
    """
    result = {
        "reference_low": None,
        "reference_high": None,
        "reference_type": "range",
        "reference_text": range_str or "",
    }

    if not range_str:
        return result

    norm = (
        str(range_str)
        .replace("–", "-")
        .replace("—", "-")
        .replace("≤", "<=")
        .replace("≥", ">=")
        .strip()
    )

    # "low - high" or "low to high"
    range_match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*(?:-|to)\s*(\d+(?:[.,]\d+)?)",
        norm,
        re.IGNORECASE,
    )
    if range_match:
        low = _to_float(range_match.group(1))
        high = _to_float(range_match.group(2))
        if low is not None and high is not None and low <= high:
            result["reference_low"] = low
            result["reference_high"] = high
            result["reference_type"] = "range"
            return result

    # "up to 200", "less than 200", "below 200"
    lt_match = re.search(
        r"(?:up\s*to|upto|less\s*than|below|<=|<)\s*(\d+(?:[.,]\d+)?)",
        norm,
        re.IGNORECASE,
    )
    if lt_match:
        result["reference_high"] = _to_float(lt_match.group(1))
        result["reference_type"] = "less_than"
        return result

    # "greater than 40", "above 40", ">= 40", "> 40"
    gt_match = re.search(
        r"(?:greater\s*than|above|more\s*than|>=|>)\s*(\d+(?:[.,]\d+)?)",
        norm,
        re.IGNORECASE,
    )
    if gt_match:
        result["reference_low"] = _to_float(gt_match.group(1))
        result["reference_type"] = "greater_than"
        return result

    # Two numbers with no separator (e.g. "12.0 16.0")
    two_match = re.search(r"(\d+(?:[.,]\d+)?)\s+(\d+(?:[.,]\d+)?)", norm)
    if two_match:
        low = _to_float(two_match.group(1))
        high = _to_float(two_match.group(2))
        if low is not None and high is not None and low < high:
            result["reference_low"] = low
            result["reference_high"] = high
            result["reference_type"] = "range"
            return result

    return result


def _to_float(raw: str):
    try:
        text = str(raw).strip().replace(" ", "")
        base = text.split(".", 1)[0]
        if re.match(r"^\d{1,3}(?:,\d{3})+$", base) or re.match(
            r"^\d{1,2}(?:,\d{2})+,\d{3}$", base
        ):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
        return float(text)
    except (TypeError, ValueError):
        return None
