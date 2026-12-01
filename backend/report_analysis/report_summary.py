from typing import Dict, Any, List


def _compare_value(finding: Dict[str, Any]) -> str:
    """Compare a finding using its normalised values when available."""
    value = finding.get("normalized_value")
    if value is None:
        value = finding.get("value")

    low = finding.get("normalized_reference_low")
    high = finding.get("normalized_reference_high")
    if low is None:
        low = finding.get("reference_low")
    if high is None:
        high = finding.get("reference_high")

    ref_type = finding.get("reference_type") or "range"

    if value is None or (low is None and high is None):
        return "UNKNOWN"

    # A unit mismatch leaves normalised_value as None but the raw value intact.
    # In that case the extractor has already flagged the finding; do not produce
    # a misleading HIGH/LOW status.
    if finding.get("needs_verification") and finding.get("normalized_value") is None:
        return "UNKNOWN"

    if ref_type == "less_than" and high is not None:
        return "HIGH" if value >= high else "NORMAL"
    if ref_type == "greater_than" and low is not None:
        return "LOW" if value <= low else "NORMAL"

    if low is not None and value < low:
        return "LOW"
    if high is not None and value > high:
        return "HIGH"
    return "NORMAL"


def analyze_and_compare(findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Compares the extracted values with their reference ranges.

    The comparison prefers the normalised value/reference fields produced by the
    extractor.  The original measured value is never modified.
    """
    analyzed_findings = []
    for finding in findings:
        copy = finding.copy()
        copy["status"] = _compare_value(finding)
        analyzed_findings.append(copy)
    return analyzed_findings


def generate_findings_summary(findings: List[Dict[str, Any]]) -> str:
    """Generates a concise textual summary based strictly on the findings."""
    if not findings:
        return "No laboratory values were recognized in the uploaded report."

    abnormals = [f for f in findings if f.get("status") in ["HIGH", "LOW"]]
    normal_count = sum(1 for f in findings if f.get("status") == "NORMAL")
    unknown_count = sum(1 for f in findings if f.get("status") == "UNKNOWN")

    total = len(findings)
    summary_parts = [f"{total} laboratory value{'s' if total > 1 else ''} identified."]

    if abnormals:
        abnormal_descs = []
        for f in abnormals:
            display = f.get("original_test_name") or f.get("test_name") or "Parameter"
            ref_str = f" (reference: {f['reference_text']})" if f.get("reference_text") else ""
            abnormal_descs.append(f"{display} is {f['status']}{ref_str}")
        summary_parts.append("Out-of-range markers: " + ", ".join(abnormal_descs) + ".")
    elif normal_count:
        summary_parts.append(
            "No out-of-range values were detected among the parameters that could be evaluated."
        )
    else:
        summary_parts.append(
            "No parameter could be compared with a reference range; the extracted values "
            "need verification."
        )

    if unknown_count > 0:
        summary_parts.append(
            f"{unknown_count} parameter{'s' if unknown_count > 1 else ''} could not be evaluated "
            "confidently because the value, unit or reference range needs verification."
        )

    return " ".join(summary_parts)
