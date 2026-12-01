"""Deterministic interpretation layer for laboratory (blood) reports.

The interpreter receives the *already extracted* findings (value, unit,
reference range, status) and produces the plain-language sections required by
the blood-report UI:

* overall status and counts
* a per-parameter explanation (what is the problem, what it may indicate,
  possible reasons, what to do next)
* key abnormal findings ordered by clinical priority
* normal parameters
* conditional recommendations based only on the actual abnormalities
* OCR / verification notes
* a final clinical interpretation with a disclaimer

It never invents a measured value, never changes a test name and never states a
definite diagnosis.  Every association is phrased as a possibility.
"""

from typing import Any, Dict, List, Optional

from report_analysis.lab_knowledge import (
    CATEGORY_ORDER,
    DISCLAIMER,
    GENERIC_HIGH,
    GENERIC_LOW,
    GENERIC_UNKNOWN,
    PARAMETERS,
)


STATUS_LABEL = {"HIGH": "HIGH", "LOW": "LOW", "NORMAL": "NORMAL", "UNKNOWN": "UNKNOWN"}

OVERALL_NORMAL = "Normal"
OVERALL_SOME = "Some Abnormal Values"
OVERALL_MULTIPLE = "Multiple Abnormal Values"
OVERALL_VERIFY = "Values Need Verification"
OVERALL_NONE = "No Values Detected"


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def _fmt_number(value: Optional[float]) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    if num == int(num):
        return str(int(num))
    text = f"{num:.4f}".rstrip("0").rstrip(".")
    return text


def _value_text(finding: Dict[str, Any]) -> str:
    raw = finding.get("value_raw")
    if raw:
        base = str(raw).strip()
    else:
        base = _fmt_number(finding.get("value"))
    unit = (finding.get("unit") or "").strip()
    return f"{base} {unit}".strip() if base else "Not detected"


def _reference_text(finding: Dict[str, Any]) -> str:
    text = (finding.get("reference_text") or "").strip()
    if text:
        unit = (finding.get("reference_unit") or finding.get("unit") or "").strip()
        if unit and unit.lower() not in text.lower():
            return f"{text} {unit}"
        return text
    low = finding.get("reference_low")
    high = finding.get("reference_high")
    ref_type = finding.get("reference_type") or "range"
    unit = (finding.get("reference_unit") or finding.get("unit") or "").strip()
    if ref_type == "less_than" and high is not None:
        text = f"< {_fmt_number(high)}"
    elif ref_type == "greater_than" and low is not None:
        text = f"> {_fmt_number(low)}"
    elif low is not None and high is not None:
        text = f"{_fmt_number(low)} - {_fmt_number(high)}"
    elif low is not None:
        text = f"> {_fmt_number(low)}"
    elif high is not None:
        text = f"< {_fmt_number(high)}"
    else:
        return "Not provided in the report"
    return f"{text} {unit}".strip()


def _display_name(finding: Dict[str, Any]) -> str:
    return (
        finding.get("original_test_name")
        or finding.get("display_name")
        or finding.get("test_name")
        or "Unknown parameter"
    )


def _knowledge_key(finding: Dict[str, Any]) -> Optional[str]:
    key = finding.get("canonical_name")
    if key:
        return key
    name = (finding.get("test_name") or "").upper()
    return name if name in PARAMETERS else None


def _sort_key(finding: Dict[str, Any]):
    weight = 0
    info = PARAMETERS.get(_knowledge_key(finding) or "")
    if info:
        weight = info.get("weight", 5)
    status_rank = {"LOW": 2, "HIGH": 2, "UNKNOWN": 1, "NORMAL": 0}.get(
        finding.get("status", "UNKNOWN"), 0
    )
    return (-status_rank, -weight, _display_name(finding))


# ---------------------------------------------------------------------------
# Critical thresholds
# ---------------------------------------------------------------------------
def _is_critical(finding: Dict[str, Any]) -> bool:
    info = PARAMETERS.get(_knowledge_key(finding) or "")
    if not info:
        return False
    if finding.get("status") not in ("HIGH", "LOW"):
        return False
    value = finding.get("normalized_value")
    if value is None:
        return False
    critical_high = info.get("critical_high")
    critical_low = info.get("critical_low")
    if finding["status"] == "HIGH" and critical_high is not None and value >= critical_high:
        return True
    if finding["status"] == "LOW" and critical_low is not None and value <= critical_low:
        return True
    return False


def _critical_note(finding: Dict[str, Any]) -> str:
    info = PARAMETERS.get(_knowledge_key(finding) or "")
    if not info:
        return ""
    if finding.get("status") == "HIGH" and info.get("critical_high") is not None:
        return (
            "This value is in a range that may need prompt medical review. "
            "Please contact a healthcare professional without delay."
        )
    if finding.get("status") == "LOW" and info.get("critical_low") is not None:
        return (
            "This value is in a range that may need prompt medical review. "
            "Please contact a healthcare professional without delay."
        )
    return ""


# ---------------------------------------------------------------------------
# Per-finding interpretation
# ---------------------------------------------------------------------------
def _interpret_finding(finding: Dict[str, Any]) -> Dict[str, Any]:
    status = finding.get("status", "UNKNOWN")
    key = _knowledge_key(finding)
    info = PARAMETERS.get(key or "")
    display = _display_name(finding)
    about = info["about"] if info else ""

    if status == "HIGH":
        template = info["high"] if info else GENERIC_HIGH
        problem = (
            f"{display} is above the reference range printed on this report. "
            f"{about}".strip()
        )
    elif status == "LOW":
        template = info["low"] if info else GENERIC_LOW
        problem = (
            f"{display} is below the reference range printed on this report. "
            f"{about}".strip()
        )
    elif status == "NORMAL":
        template = None
        normal_note = (
            info.get("normal_note")
            if info
            else f"{display} is within the reference range printed on the report."
        )
        problem = normal_note
    else:
        template = GENERIC_UNKNOWN
        problem = (
            f"A reliable interpretation of {display} cannot be produced because the "
            "value, unit or reference range could not be confirmed."
        )

    if status in ("HIGH", "LOW"):
        indicates = template["indicates"]
        reasons = list(template["reasons"])
        next_steps = list(template["next_steps"])
        significance = template.get("significance") or indicates
        short = (
            f"{display} is {status.lower()} compared with the reference range. "
            + indicates
        )
    elif status == "UNKNOWN":
        indicates = template["indicates"]
        reasons = list(template["reasons"])
        next_steps = list(template["next_steps"])
        significance = indicates
        short = problem
    else:
        indicates = ""
        reasons = []
        next_steps = []
        significance = ""
        short = problem

    if _is_critical(finding):
        note = _critical_note(finding)
        if note:
            next_steps = [note] + [s for s in next_steps if s != note]

    return {
        "problem": problem,
        "indicates": indicates,
        "possible_reasons": reasons,
        "next_steps": next_steps,
        "significance": significance,
        "explanation": short,
        "critical": _is_critical(finding),
    }


# ---------------------------------------------------------------------------
# Conditional recommendations
# ---------------------------------------------------------------------------
def _conditional_recommendations(findings: List[Dict[str, Any]]) -> List[str]:
    recs: List[str] = []
    by_key: Dict[str, Dict[str, Any]] = {}
    for finding in findings:
        key = _knowledge_key(finding)
        if key:
            by_key[key] = finding

    def add(text: str) -> None:
        if text and text not in recs:
            recs.append(text)

    hb = by_key.get("HEMOGLOBIN")
    if hb and hb.get("status") == "LOW":
        add(
            "Because hemoglobin is below the reference range, anemia is one possible "
            "concern. A doctor may consider iron studies, ferritin, vitamin B12 and "
            "folate testing depending on your symptoms and clinical context."
        )

    wbc = by_key.get("WBC")
    if wbc and wbc.get("status") == "HIGH":
        add(
            "Because the white blood cell count is above the reference range, infection, "
            "inflammation and other causes are possible. Clinical correlation and "
            "follow-up testing may be appropriate."
        )

    plt = by_key.get("PLATELETS")
    if plt and plt.get("status") in ("HIGH", "LOW"):
        direction = "high" if plt["status"] == "HIGH" else "low"
        add(
            f"The platelet count is {direction} compared with the laboratory reference "
            "range. The actual count and range should guide interpretation; a repeat "
            "complete blood count and clinical review may be considered."
        )

    for glucose_key in ("GLUCOSE", "HBA1C"):
        g = by_key.get(glucose_key)
        if g and g.get("status") == "HIGH":
            add(
                "Glucose or HbA1c is elevated. A single reading may not be enough to "
                "confirm diabetes; confirmatory testing such as fasting glucose, HbA1c "
                "or an oral glucose tolerance test may be appropriate."
            )
            break

    lipid_abnormal = [
        k for k in ("TOTAL_CHOLESTEROL", "LDL", "TRIGLYCERIDES", "HDL") if k in by_key
        and by_key[k].get("status") in ("HIGH", "LOW")
    ]
    if lipid_abnormal:
        add(
            "One or more lipid values are outside the reference range. Elevated "
            "cholesterol is relevant to long-term cardiovascular risk; a doctor can "
            "assess the full lipid profile and discuss general diet and lifestyle "
            "considerations."
        )

    if any(_is_critical(f) for f in findings):
        add(
            "At least one value is in a range that may need prompt medical review. "
            "Please contact a healthcare professional without delay, especially if you "
            "have symptoms."
        )

    return recs


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def interpret_findings(
    findings: List[Dict[str, Any]],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the complete laboratory interpretation object."""
    metadata = metadata or {}
    findings = [f for f in (findings or []) if isinstance(f, dict)]

    total = len(findings)
    high = sum(1 for f in findings if f.get("status") == "HIGH")
    low = sum(1 for f in findings if f.get("status") == "LOW")
    normal = sum(1 for f in findings if f.get("status") == "NORMAL")
    unknown = sum(1 for f in findings if f.get("status") not in ("HIGH", "LOW", "NORMAL"))
    abnormal = high + low

    if total == 0:
        overall_status = OVERALL_NONE
    elif abnormal == 0 and normal == 0:
        # Parameters were detected but none could be reliably evaluated. Never
        # call this "Normal": an unknown value must not be presented as normal.
        overall_status = OVERALL_VERIFY
    elif abnormal == 0:
        overall_status = OVERALL_NORMAL
    elif abnormal <= 2:
        overall_status = OVERALL_SOME
    else:
        overall_status = OVERALL_MULTIPLE

    detailed: List[Dict[str, Any]] = []
    for finding in sorted(findings, key=_sort_key):
        interpretation = _interpret_finding(finding)
        item = dict(finding)
        item.update(
            {
                "display_name": _display_name(finding),
                "value_text": _value_text(finding),
                "reference_display": _reference_text(finding),
                "interpretation": interpretation,
                "priority": (
                    0
                    if interpretation["critical"]
                    else 1
                    if finding.get("status") in ("HIGH", "LOW")
                    else 2
                    if finding.get("status") == "UNKNOWN"
                    else 3
                ),
            }
        )
        detailed.append(item)

    abnormal_items = [f for f in detailed if f.get("status") in ("HIGH", "LOW")]
    normal_items = [f for f in detailed if f.get("status") == "NORMAL"]
    unknown_items = [
        f for f in detailed if f.get("status") not in ("HIGH", "LOW", "NORMAL")
    ]

    key_findings = []
    for item in sorted(
        abnormal_items,
        key=lambda f: (
            0 if f["interpretation"]["critical"] else 1,
            -PARAMETERS.get(_knowledge_key(f) or "", {}).get("weight", 5),
            _display_name(f),
        ),
    ):
        interp = item["interpretation"]
        key_findings.append(
            {
                "test_name": item.get("test_name"),
                "display_name": item.get("display_name"),
                "original_test_name": item.get("original_test_name"),
                "value": item.get("value"),
                "value_text": item.get("value_text"),
                "unit": item.get("unit"),
                "reference_display": item.get("reference_display"),
                "status": item.get("status"),
                "critical": interp["critical"],
                "explanation": interp["explanation"],
                "indicates": interp["indicates"],
                "possible_reasons": interp["possible_reasons"],
                "next_step": interp["next_steps"][0] if interp["next_steps"] else "",
                "next_steps": interp["next_steps"],
                "problem": interp["problem"],
            }
        )

    normal_parameters = [
        {
            "test_name": item.get("test_name"),
            "display_name": item.get("display_name"),
            "original_test_name": item.get("original_test_name"),
            "value_text": item.get("value_text"),
            "reference_display": item.get("reference_display"),
            "status": "NORMAL",
            "note": item["interpretation"]["explanation"],
        }
        for item in normal_items
    ]

    verification_items = []
    for item in detailed:
        notes = item.get("verification_notes") or []
        if item.get("needs_verification") or notes:
            verification_items.append(
                {
                    "test_name": item.get("test_name"),
                    "display_name": item.get("display_name"),
                    "original_test_name": item.get("original_test_name"),
                    "value_text": item.get("value_text"),
                    "reference_display": item.get("reference_display"),
                    "status": item.get("status"),
                    "notes": list(notes)
                    or [
                        "This value could not be fully validated against the reference range."
                    ],
                }
            )

    recommendations = _conditional_recommendations(detailed)

    # General guidance is included only when there is something to act on.
    if abnormal_items or verification_items:
        general = (
            "Share this report with a qualified healthcare professional for a full "
            "assessment that includes your symptoms, medical history and examination."
        )
        if general not in recommendations:
            recommendations.append(general)

    if not recommendations:
        recommendations = [
            "No out-of-range values were detected among the parameters that could be "
            "evaluated. Continue routine health checks and discuss this report with your "
            "doctor at your next visit."
        ]

    summary = _build_summary(
        overall_status, total, high, low, normal, unknown, key_findings
    )
    final_interpretation = _build_final_interpretation(
        overall_status,
        key_findings,
        unknown_items,
        metadata,
    )

    verified_count = total - len(verification_items)

    return {
        "overall_status": overall_status,
        "counts": {
            "total": total,
            "high": high,
            "low": low,
            "normal": normal,
            "unknown": unknown,
            "abnormal": abnormal,
        },
        "summary": summary,
        "key_findings": key_findings,
        "normal_parameters": normal_parameters,
        "recommendations": recommendations,
        "verification": {
            "total": total,
            "verified_count": verified_count,
            "needs_verification_count": len(verification_items),
            "items": verification_items,
        },
        "detailed_findings": detailed,
        "final_interpretation": final_interpretation,
        "disclaimer": DISCLAIMER,
        "metadata": {
            "patient_name": metadata.get("patient_name"),
            "age": metadata.get("age"),
            "gender": metadata.get("gender"),
            "hospital": metadata.get("hospital"),
            "date": metadata.get("date"),
            "report_number": metadata.get("report_number"),
        },
    }


# Backwards-friendly alias.
interpret_lab_report = interpret_findings


def _build_summary(
    overall_status: str,
    total: int,
    high: int,
    low: int,
    normal: int,
    unknown: int,
    key_findings: List[Dict[str, Any]],
) -> str:
    if total == 0:
        return (
            "No laboratory parameters could be recognised in the uploaded document. "
            "Please check that the report is clear, complete and correctly oriented, or "
            "upload a higher-quality scan."
        )

    parts = [f"Overall status: {overall_status}."]
    parts.append(
        f"{total} parameter{'s' if total != 1 else ''} analysed: "
        f"{high} high, {low} low, {normal} normal"
        + (f", {unknown} could not be evaluated." if unknown else ".")
    )

    if key_findings:
        names = ", ".join(
            f"{item['display_name']} ({item['status']})" for item in key_findings[:6]
        )
        more = "" if len(key_findings) <= 6 else f" and {len(key_findings) - 6} more"
        parts.append(f"Values requiring attention: {names}{more}.")
    elif unknown:
        parts.append(
            "Some values could not be evaluated because the unit or reference range "
            "needs verification."
        )
    else:
        parts.append(
            "All recognised parameters are within the reference ranges printed on the report."
        )

    return " ".join(parts)


def _build_final_interpretation(
    overall_status: str,
    key_findings: List[Dict[str, Any]],
    unknown_items: List[Dict[str, Any]],
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    critical = [f for f in key_findings if f.get("critical")]
    high = [f for f in key_findings if f.get("status") == "HIGH"]
    low = [f for f in key_findings if f.get("status") == "LOW"]

    paragraphs: List[str] = []

    if overall_status == OVERALL_NONE:
        paragraphs.append(
            "No laboratory values could be reliably extracted from this document, so no "
            "interpretation can be made. Please confirm the image quality or upload the "
            "report again."
        )
    elif overall_status == OVERALL_VERIFY:
        paragraphs.append(
            "The extracted parameters could not be evaluated because their units or "
            "reference ranges could not be confirmed. No normal/abnormal conclusion can "
            "be drawn from these values until they are checked against the original "
            "laboratory report."
        )
    elif not key_findings:
        text = (
            "No out-of-range values were detected among the parameters that could be "
            "evaluated. This is reassuring, but laboratory values must still be "
            "interpreted together with symptoms, medical history and examination."
        )
        if unknown_items:
            text += (
                " Some parameters could not be evaluated because their unit or reference "
                "range needs verification."
            )
        paragraphs.append(text)
    else:
        if critical:
            lead = "The findings that deserve attention first are: "
        else:
            lead = "The main abnormalities are: "
        names = ", ".join(
            f"{f['display_name']} ({f['status']}, {f['value_text']})"
            for f in key_findings[:6]
        )
        more = "" if len(key_findings) <= 6 else f", and {len(key_findings) - 6} more"
        paragraphs.append(lead + names + more + ".")

        associations = []
        for finding in key_findings[:4]:
            significance = (finding.get("indicates") or "").strip()
            if significance:
                associations.append(f"{finding['display_name']}: {significance}")
        if associations:
            paragraphs.append(
                "What these values could indicate (possibilities only, not confirmed "
                "diagnoses): " + " ".join(associations)
            )

        direction = []
        if high:
            direction.append(f"{len(high)} high")
        if low:
            direction.append(f"{len(low)} low")
        paragraphs.append(
            "The report shows "
            + " and ".join(direction)
            + " value(s) outside the reference range. These should be discussed with a "
            "doctor so they can be interpreted in the context of your symptoms and "
            "medical history."
        )

        if critical:
            paragraphs.append(
                "One or more values may require prompt medical evaluation. Please contact "
                "a healthcare professional without delay rather than waiting for a "
                "routine appointment."
            )
        else:
            paragraphs.append(
                "Unless you have significant symptoms, these findings are usually "
                "reviewed at a routine medical visit; ask your doctor whether repeat or "
                "additional testing is appropriate."
            )

    if unknown_items:
        names = ", ".join(f["display_name"] for f in unknown_items[:5])
        more = "" if len(unknown_items) <= 5 else f" and {len(unknown_items) - 5} more"
        paragraphs.append(
            f"The following parameter(s) need manual verification before interpretation: "
            f"{names}{more}. The original laboratory report should be checked."
        )

    patient = (metadata.get("patient_name") or "").strip()
    greeting = f"{patient}, " if patient else ""

    if overall_status == OVERALL_VERIFY:
        headline = (
            f"{greeting}the extracted values need verification before they can be "
            "interpreted."
        )
    elif key_findings:
        headline = (
            f"{greeting}this report contains {len(key_findings)} value(s) outside the "
            "reference range."
        )
    else:
        headline = (
            f"{greeting}no out-of-range values were detected among the evaluated "
            "parameters."
        )

    return {
        "headline": headline,
        "paragraphs": paragraphs,
        "priority_findings": [f["display_name"] for f in critical] or [
            f["display_name"] for f in key_findings[:3]
        ],
        "prompt_attention": bool(critical),
        "discuss_with_doctor": (
            "Discuss these results with a qualified healthcare professional, who can "
            "correlate them with your symptoms, medicines and medical history."
        ),
        "disclaimer": DISCLAIMER,
    }
