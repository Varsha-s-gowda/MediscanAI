"""Laboratory-report extraction with OCR/unit validation.

The extractor deliberately keeps the value and test name exactly as they were
read.  It adds *derived* fields (a canonical key, a comparison value, a status
hint) but never overwrites the measured number or the printed test name.

If a unit or reference range is missing or internally inconsistent, the finding
is kept and flagged with ``needs_verification`` instead of being silently
"fixed".
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from report_analysis.lab_knowledge import PARAMETERS
from report_analysis.reference_parser import parse_reference_range
from report_analysis.units import (
    ANALYTE_RULES,
    canonical_unit,
    convert_to_base,
    looks_like_unit,
    units_compatible,
)

# Backwards-compatible aliases for older imports.
COMMON_TESTS = {
    "hemoglobin": ["hemoglobin", "haemoglobin", "hb"],
    "wbc": ["wbc", "white blood cell count", "white blood cells", "leukocytes"],
    "rbc": ["rbc", "red blood cell count", "red blood cells", "erythrocytes"],
    "platelets": ["platelets", "platelet count", "plt"],
    "glucose": ["glucose", "blood sugar", "sugar", "fasting glucose"],
    "cholesterol": ["cholesterol", "total cholesterol"],
    "creatinine": ["creatinine", "cr"],
    "urea": ["urea", "blood urea nitrogen", "bun"],
    "bilirubin": ["bilirubin", "total bilirubin"],
    "sgot": ["sgot", "ast", "aspartate aminotransferase"],
    "sgpt": ["sgpt", "alt", "alanine aminotransferase"],
    "tsh": ["tsh", "thyroid stimulating hormone"],
    "t3": ["t3", "triiodothyronine"],
    "t4": ["t4", "thyroxine"],
}

UNIT_MAP = {
    "mg/dl": "mg/dL",
    "g/dl": "g/dL",
    "mmol/l": "mmol/L",
    "/ul": "/µL",
    "/µl": "/µL",
    "cells/ul": "/µL",
    "lakh/ul": "lakh/µL",
    "million/ul": "million/µL",
}


def normalize_unit(unit_str: str) -> str:
    """Public compatibility helper: return a display-friendly unit."""
    if not unit_str:
        return ""
    u = canonical_unit(unit_str)
    display = {
        "mg/dl": "mg/dL",
        "g/dl": "g/dL",
        "mmol/l": "mmol/L",
        "/µl": "/µL",
        "k/µl": "×10³/µL",
        "x10^3/µl": "×10³/µL",
        "10^3/µl": "×10³/µL",
        "lakh/µl": "lakh/µL",
        "million/µl": "million/µL",
        "m/µl": "million/µL",
        "x10^6/µl": "million/µL",
        "10^6/µl": "million/µL",
        "u/l": "U/L",
        "iu/l": "IU/L",
        "miu/l": "mIU/L",
        "µg/dl": "µg/dL",
        "ug/dl": "µg/dL",
        "ng/ml": "ng/mL",
        "pg/ml": "pg/mL",
        "mm/hr": "mm/hr",
        "ml/min/1.73m2": "mL/min/1.73m²",
    }
    return display.get(u, unit_str.strip())


def extract_reference_from_line(line: str) -> str:
    """Compatibility helper: find a reference-range substring."""
    text, _, _, _ = _find_reference(line)
    return text


# ---------------------------------------------------------------------------
# Alias index
# ---------------------------------------------------------------------------
def _build_alias_index() -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    for key, info in PARAMETERS.items():
        for alias in info.get("aliases", []):
            a = (alias or "").strip().lower()
            if a:
                pairs.append((a, key))
    # Longest first so "hemoglobin a1c" wins over "hemoglobin".
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


ALIAS_INDEX = _build_alias_index()


def _alias_regex(alias: str) -> re.Pattern:
    # Custom boundaries because aliases such as "na+" contain punctuation.
    return re.compile(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", re.IGNORECASE)


COMPILED_ALIASES = [(alias, key, _alias_regex(alias)) for alias, key in ALIAS_INDEX]


def _best_alias_match(line: str) -> Optional[Tuple[str, str, int, int]]:
    """Return (alias, key, start, end) for the best test-name match in a line."""
    best = None
    for alias, key, rx in COMPILED_ALIASES:
        match = rx.search(line)
        if not match:
            continue
        candidate = (alias, key, match.start(), match.end())
        if best is None:
            best = candidate
            continue
        # Prefer the left-most match; on a tie prefer the longer alias.
        if candidate[2] < best[2] or (
            candidate[2] == best[2]
            and (candidate[3] - candidate[2]) > (best[3] - best[2])
        ):
            best = candidate
    return best


def _is_metadata_line(line: str) -> bool:
    low = line.lower()
    metadata_words = [
        "patient", "doctor", "dr.", "phone", "mobile", "date", "age", "years",
        "sex", "gender", "address", "hospital", "lab no", "report no", "barcode",
        "sample", "collected", "received", "referred", "uhid", "mrn", "invoice",
        "bill", "registration", "printed", "page ", "end of report",
    ]
    return any(word in low for word in metadata_words)


REFERENCE_LABEL_RX = re.compile(
    r"^\s*(?:reference|ref|normal|biological)\b", re.IGNORECASE
)


def _is_reference_label_line(line: str) -> bool:
    """A standalone "Reference Range:" header rather than a per-test value."""
    return bool(REFERENCE_LABEL_RX.match(line or ""))


# ---------------------------------------------------------------------------
# Number / unit / range parsing
# ---------------------------------------------------------------------------
NUMBER_RX = re.compile(
    r"([<>]=?)?\s*(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
)
RANGE_RX = re.compile(
    r"(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?:-|–|—|to|TO|To)\s*"
    r"(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
)
TWO_NUMBER_RX = re.compile(
    r"(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s+"
    r"(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
)

GROUPED_THOUSANDS_RX = re.compile(r"^\d{1,3}(?:,\d{3})+$")
INDIAN_GROUPING_RX = re.compile(r"^\d{1,2}(?:,\d{2})+,\d{3}$")


def _to_float(raw: str) -> Optional[float]:
    try:
        text = str(raw).strip().replace(" ", "")
        base = text.split(".", 1)[0]
        if GROUPED_THOUSANDS_RX.match(base) or INDIAN_GROUPING_RX.match(base):
            # Western (210,000) or Indian (2,10,000) thousands grouping.
            text = text.replace(",", "")
        else:
            # Decimal comma (1,2) used by some laboratories.
            text = text.replace(",", ".")
        return float(text)
    except (TypeError, ValueError):
        return None


def _numbers(text: str) -> List[Dict[str, Any]]:
    out = []
    for match in NUMBER_RX.finditer(text):
        value = _to_float(match.group(2))
        if value is None:
            continue
        out.append({
            "raw": match.group(0).strip(),
            "operator": (match.group(1) or "").strip(),
            "value": value,
            "start": match.start(),
            "end": match.end(),
        })
    return out


def _find_reference(text: str) -> Tuple[str, Optional[float], Optional[float], Optional[str]]:
    """Find the first reference range in *text*.

    Returns ``(reference_text, low, high, reference_type)``.  ``reference_text``
    is the literal substring found in the report so it can be shown unchanged.
    """
    if not text:
        return "", None, None, None

    norm = text.replace("–", "-").replace("—", "-")

    match = RANGE_RX.search(norm)
    if match:
        low = _to_float(match.group(1))
        high = _to_float(match.group(2))
        if low is not None and high is not None and low <= high:
            return match.group(0), low, high, "range"

    for pattern, ref_type, group in [
        (r"(?:<=|≤)\s*(\d+(?:[.,]\d+)?)", "less_than", 1),
        (r"(?:>=\s*|≥\s*)(\d+(?:[.,]\d+)?)", "greater_than", 1),
        (r"(?:up\s*to|upto|less\s*than|below)\s*(\d+(?:[.,]\d+)?)", "less_than", 1),
        (r"(?:greater\s*than|above|more\s*than)\s*(\d+(?:[.,]\d+)?)", "greater_than", 1),
        (r"<\s*(\d+(?:[.,]\d+)?)", "less_than", 1),
        (r">\s*(\d+(?:[.,]\d+)?)", "greater_than", 1),
    ]:
        m = re.search(pattern, norm, re.IGNORECASE)
        if m:
            value = _to_float(m.group(group))
            if value is None:
                continue
            if ref_type == "less_than":
                return m.group(0), None, value, ref_type
            return m.group(0), value, None, ref_type

    # "12.0 16.0" (two numbers with no dash)
    m = TWO_NUMBER_RX.search(norm)
    if m:
        low = _to_float(m.group(1))
        high = _to_float(m.group(2))
        if low is not None and high is not None and low < high:
            return m.group(0), low, high, "range"

    return "", None, None, None


def _unit_from_text(text: str) -> str:
    for raw in re.split(r"[\s,;]+", text or ""):
        token = raw.strip("()[]{}:.-")
        if not token:
            continue
        if token.lower() in ("h", "l", "high", "low", "normal", "abnormal"):
            continue
        if looks_like_unit(token):
            # Keep the original display form (before canonicalisation).
            return token
    return ""


def _reference_display(text: str, low: Optional[float], high: Optional[float], ref_type: Optional[str]) -> str:
    if not text and low is None and high is None:
        return ""
    if text:
        return text
    if ref_type == "less_than" and high is not None:
        return f"< {high:g}"
    if ref_type == "greater_than" and low is not None:
        return f"> {low:g}"
    if low is not None and high is not None:
        return f"{low:g} - {high:g}"
    return ""


def _parse_segment(segment: str) -> Dict[str, Any]:
    """Parse value, unit, and reference from the part of a line after the name."""
    segment = segment.strip(" \t:=-–—")
    numbers = _numbers(segment)
    if not numbers:
        return {"value": None}

    range_match = RANGE_RX.search(segment.replace("–", "-").replace("—", "-"))
    range_span = None
    range_low = range_high = None
    range_text = ""
    range_type = None
    range_reference_unit = ""
    if range_match:
        low = _to_float(range_match.group(1))
        high = _to_float(range_match.group(2))
        if low is not None and high is not None and low <= high:
            range_span = range_match.span()
            range_low, range_high = low, high
            range_text = range_match.group(0)
            range_type = "range"
            # A unit can follow the range even when it is outside the matched
            # substring (e.g. "0.5 - 1.2 mg/dL").
            range_reference_unit = _unit_from_text(segment[range_span[1]:])

    # Choose the measured value.  Normally it is the first number.  If the line
    # puts the reference range first (e.g. "12 - 16 10.2"), use the number after
    # the range.
    value_token = None
    if range_span and range_span[0] <= numbers[0]["start"]:
        after = [n for n in numbers if n["start"] >= range_span[1]]
        if after:
            value_token = after[0]
    if value_token is None:
        value_token = numbers[0]

    # Find a reference range after the value if we did not already have one.
    if range_span is None:
        tail = segment[value_token["end"]:]
        ref_text, ref_low, ref_high, ref_type = _find_reference(tail)
        if ref_text:
            range_text, range_low, range_high, range_type = ref_text, ref_low, ref_high, ref_type
            range_span = (value_token["end"], len(segment))
            range_reference_unit = _unit_from_text(tail)

    unit = _unit_from_text(segment)
    if not unit:
        unit = range_reference_unit or _unit_from_text(range_text)

    return {
        "value": value_token["value"],
        "value_operator": value_token["operator"],
        "value_raw": value_token["raw"],
        "unit": unit,
        "reference_text": _reference_display(range_text, range_low, range_high, range_type),
        "reference_low": range_low,
        "reference_high": range_high,
        "reference_type": range_type or "range",
        "reference_unit": range_reference_unit or _unit_from_text(range_text),
    }


# ---------------------------------------------------------------------------
# Unit validation / comparison preparation
# ---------------------------------------------------------------------------
def _unit_allowed(key: Optional[str], unit: str) -> bool:
    if not key or not unit:
        return True
    rule = ANALYTE_RULES.get(key)
    if not rule:
        return True
    return canonical_unit(unit) in rule["units"]


def _prepare_comparison(
    key: Optional[str],
    value: Optional[float],
    unit: str,
    ref_low: Optional[float],
    ref_high: Optional[float],
    ref_unit: str,
) -> Dict[str, Any]:
    """Return normalised values and verification notes.

    The printed value is never changed.  ``normalized_value`` is a separate
    field used only for status comparison.
    """
    notes: List[str] = []
    needs_verification = False
    normalized_value = None
    normalized_low = None
    normalized_high = None

    if value is None:
        return {
            "normalized_value": None,
            "normalized_reference_low": None,
            "normalized_reference_high": None,
            "needs_verification": True,
            "verification_notes": ["Measured value could not be read confidently."],
            "unit": unit,
        }

    if not unit and not ref_unit:
        notes.append("Unit was not detected in the report.")
        needs_verification = True
    if ref_low is None and ref_high is None:
        notes.append("Reference range was not found in the report.")
        needs_verification = True

    compare_unit = unit or ref_unit
    ref_compare_unit = ref_unit or unit

    if unit and not _unit_allowed(key, unit):
        notes.append(
            f"The unit '{unit}' is not typical for this test and may have been misread."
        )
        needs_verification = True
        return {
            "normalized_value": None,
            "normalized_reference_low": None,
            "normalized_reference_high": None,
            "needs_verification": True,
            "verification_notes": notes,
            "unit": unit,
        }

    if compare_unit and ref_compare_unit and not units_compatible(compare_unit, ref_compare_unit, key):
        notes.append(
            "The value and the reference range appear to use different units."
        )
        needs_verification = True

    can_convert = bool(compare_unit) and bool(ref_compare_unit) and units_compatible(
        compare_unit, ref_compare_unit, key
    )

    if can_convert:
        if canonical_unit(compare_unit) == canonical_unit(ref_compare_unit):
            # Same unit on both sides - no conversion needed, even for tests
            # outside the knowledge base.
            normalized_value = value
            normalized_low = ref_low
            normalized_high = ref_high
        else:
            normalized_value = convert_to_base(value, compare_unit, key)
            if ref_low is not None:
                normalized_low = convert_to_base(ref_low, ref_compare_unit, key)
            if ref_high is not None:
                normalized_high = convert_to_base(ref_high, ref_compare_unit, key)
        if normalized_value is None:
            notes.append("The measured unit could not be converted safely.")
            needs_verification = True

    if normalized_value is None and (
        not compare_unit or canonical_unit(compare_unit) == canonical_unit(ref_compare_unit)
    ):
        # No usable unit information, or identical units on both sides: compare
        # the printed numbers directly. The finding is still flagged for
        # verification, but it is not incorrectly forced to UNKNOWN.
        normalized_value = value
        normalized_low = ref_low
        normalized_high = ref_high

    return {
        "normalized_value": normalized_value,
        "normalized_reference_low": normalized_low,
        "normalized_reference_high": normalized_high,
        "needs_verification": needs_verification,
        "verification_notes": notes,
        "unit": unit or ref_unit,
    }


# ---------------------------------------------------------------------------
# Main extraction
# ---------------------------------------------------------------------------
def extract_medical_data(text: str) -> List[Dict[str, Any]]:
    """Extract laboratory parameters from cleaned report text.

    The function supports one row per line and a common two-line layout where a
    test name is on one line and its value/reference on the next line.
    """
    findings: List[Dict[str, Any]] = []
    seen_known = set()
    seen_unknown = set()
    lines = [line.rstrip() for line in (text or "").split("\n")]

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line:
            continue

        match = _best_alias_match(line)
        if match is None:
            # Generic fallback for parameters outside the knowledge base.  Only
            # accept a line that has a clear "name value" shape and is not
            # metadata or a standalone reference-range section header.
            if _is_metadata_line(line):
                continue
            if _is_reference_label_line(line):
                continue
            generic = re.match(
                r"^\s*([A-Za-z][A-Za-z0-9 .()/\-]{2,40})\s*[:\-]?\s*"
                r"([<>]?\s*(?:\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?))",
                line,
            )
            if generic:
                raw_name = generic.group(1).strip()
                if raw_name.lower() in (
                    "test", "test name", "result", "result value", "value", "range",
                    "ref", "reference", "reference range", "ref range", "normal range",
                    "reference interval", "biological reference", "biological reference interval",
                    "status", "unit", "units", "no", "id", "method", "sample", "sample type",
                    "flag", "remarks",
                ):
                    continue
                parsed = _parse_segment(line[generic.end(1):])
                if parsed.get("value") is not None:
                    findings.append(
                        _make_finding(
                            key=None,
                            original_name=raw_name,
                            parsed=parsed,
                        )
                    )
            continue

        _alias, key, start, end = match
        original_name = line[start:end].strip()
        segment = line[end:]

        parsed = _parse_segment(segment)

        # Two-line layout: a bare test name, with value/reference on the next
        # line.  Also attach a following reference-only line when the current
        # line has a value but no range.
        if parsed.get("value") is None:
            for look in range(1, 3):
                if i + look - 1 >= len(lines):
                    break
                next_line = lines[i + look - 1].strip()
                if not next_line or _best_alias_match(next_line) is not None:
                    continue
                if _is_metadata_line(next_line):
                    continue
                if _is_reference_label_line(next_line):
                    continue
                combined = _parse_segment(next_line)
                if combined.get("value") is not None:
                    parsed = combined
                    i += look
                    break
        elif parsed.get("reference_low") is None and parsed.get("reference_high") is None:
            for look in range(0, 2):
                if i + look >= len(lines):
                    break
                next_line = lines[i + look].strip()
                if not next_line or _best_alias_match(next_line) is not None:
                    continue
                if _is_metadata_line(next_line):
                    continue
                if _is_reference_label_line(next_line):
                    continue
                ref_text, ref_low, ref_high, ref_type = _find_reference(next_line)
                if ref_text and (ref_low is not None or ref_high is not None):
                    parsed["reference_text"] = _reference_display(ref_text, ref_low, ref_high, ref_type)
                    parsed["reference_low"] = ref_low
                    parsed["reference_high"] = ref_high
                    parsed["reference_type"] = ref_type or "range"
                    if not parsed.get("reference_unit"):
                        parsed["reference_unit"] = _unit_from_text(next_line)
                    i += look + 1
                    break

        if parsed.get("value") is None:
            continue

        finding = _make_finding(key=key, original_name=original_name, parsed=parsed)

        if key:
            if key in seen_known:
                continue
            seen_known.add(key)
        else:
            dedupe = (finding.get("original_test_name") or "").lower()
            if dedupe in seen_unknown:
                continue
            seen_unknown.add(dedupe)

        findings.append(finding)

    return findings


def _make_finding(
    key: Optional[str],
    original_name: str,
    parsed: Dict[str, Any],
) -> Dict[str, Any]:
    info = PARAMETERS.get(key) if key else None
    unit = normalize_unit(parsed.get("unit") or "")
    # When the printed range has no unit, the value unit almost always applies.
    ref_unit = normalize_unit(
        parsed.get("reference_unit") or parsed.get("unit") or ""
    )

    prepared = _prepare_comparison(
        key=key,
        value=parsed.get("value"),
        unit=parsed.get("unit") or "",
        ref_low=parsed.get("reference_low"),
        ref_high=parsed.get("reference_high"),
        ref_unit=parsed.get("reference_unit") or parsed.get("unit") or "",
    )

    notes = list(prepared["verification_notes"])
    # Specific, high-value OCR confusion checks.
    canonical = canonical_unit(parsed.get("unit") or "")
    if key == "CREATININE" and canonical == "%":
        notes.append(
            "A creatinine result is normally reported in mg/dL or µmol/L. A percent "
            "unit is more consistent with hematocrit/PCV, so the test name or unit "
            "may have been misread."
        )
        prepared["needs_verification"] = True
        prepared["normalized_value"] = None
    if key == "HEMATOCRIT" and canonical in ("g/dl", "g/l"):
        notes.append(
            "A hematocrit/PCV result is normally reported as a percentage. A mass "
            "concentration unit may indicate a different test was misread."
        )
        prepared["needs_verification"] = True
        prepared["normalized_value"] = None

    test_name = key if key else (original_name.title() if original_name else "Unknown Parameter")
    display_name = info["display_name"] if info else (original_name.title() if original_name else "Unknown Parameter")

    return {
        # Backwards-compatible canonical name.
        "test_name": test_name,
        "canonical_name": key,
        # Original spelling is preserved and is what the UI shows.
        "original_test_name": original_name or display_name,
        "display_name": display_name,
        "category": info["category"] if info else "Other",
        "value": parsed.get("value"),
        "value_raw": parsed.get("value_raw"),
        "value_operator": parsed.get("value_operator") or "",
        "unit": unit or ref_unit,
        "reference_low": parsed.get("reference_low"),
        "reference_high": parsed.get("reference_high"),
        "reference_type": parsed.get("reference_type") or "range",
        "reference_text": parsed.get("reference_text") or None,
        "reference_unit": ref_unit or unit,
        "normalized_value": prepared["normalized_value"],
        "normalized_reference_low": prepared["normalized_reference_low"],
        "normalized_reference_high": prepared["normalized_reference_high"],
        "needs_verification": bool(prepared["needs_verification"]),
        "verification_notes": notes,
        # Status is filled in by analyze_and_compare.
        "status": "UNKNOWN",
    }
