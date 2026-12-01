"""Unit normalisation helpers for laboratory reports.

The goal of this module is *not* to guess results.  It only converts a value
and its reference range into a common scale when both are expressed in units
that we can convert safely.  If a unit is missing or incompatible, the caller
keeps the original value untouched and marks the finding for verification.
"""

import re
from typing import Optional, Tuple


def canonical_unit(unit: Optional[str]) -> str:
    """Return a lower-case, punctuation-normalised unit string."""
    if unit is None:
        return ""
    u = str(unit).strip().lower()
    if not u:
        return ""
    u = u.replace("μ", "µ").replace("×", "x").replace("–", "-").replace("—", "-")
    u = u.replace(" ", "")
    u = u.replace("10*3", "10^3").replace("10*6", "10^6").replace("10*9", "10^9")
    u = u.replace("gm/dl", "g/dl").replace("gms/dl", "g/dl")
    u = u.replace("gm/l", "g/l").replace("gms/l", "g/l")
    u = u.replace("/ul", "/µl")
    u = u.replace("/cumm", "/µl").replace("/cu.mm", "/µl").replace("/cu mm", "/µl")
    u = u.replace("/mm3", "/µl").replace("/mm^3", "/µl")
    u = u.replace("cells/µl", "/µl").replace("cell/µl", "/µl")
    u = u.replace("cells/cumm", "/µl").replace("cell/cumm", "/µl")
    u = u.replace("lakhs/µl", "lakh/µl").replace("lakhs/ul", "lakh/µl")
    u = u.replace("lac/µl", "lakh/µl").replace("lacs/µl", "lakh/µl")
    u = u.replace("thousand/µl", "thou/µl").replace("thousands/µl", "thou/µl")
    u = u.replace("mm/h", "mm/hr")
    u = u.strip(".,;:()[]")
    return u


# Count units, converted to /µL.
COUNT_FACTORS = {
    "/µl": 1.0,
    "/µl(abs)": 1.0,
    "k/µl": 1000.0,
    "x10^3/µl": 1000.0,
    "10^3/µl": 1000.0,
    "thou/µl": 1000.0,
    "x1000/µl": 1000.0,
    "lakh/µl": 100000.0,
    "million/µl": 1000000.0,
    "m/µl": 1000000.0,
    "x10^6/µl": 1000000.0,
    "10^6/µl": 1000000.0,
    "x10^9/l": 1000.0,
    "10^9/l": 1000.0,
    "/l": 1e-6,
}

# Analyte-specific conversion rules.  Each entry maps the units seen on real
# laboratory reports to the unit used for comparison.  Values are multiplied
# by the factor.  Anything not listed is left unconverted and flagged.
ANALYTE_RULES = {
    "HEMOGLOBIN": {"base": "g/dL", "units": {"g/dl": 1.0, "g/l": 0.1, "mg/dl": 0.001}},
    "HEMATOCRIT": {"base": "%", "units": {"%": 1.0, "ratio": 100.0, "": 1.0}},
    "RBC": {"base": "million/µL", "units": {"million/µl": 1.0, "m/µl": 1.0, "x10^6/µl": 1.0,
                                            "10^6/µl": 1.0, "x10^12/l": 1.0, "10^12/l": 1.0,
                                            "/µl": 1e-6}},
    "WBC": {"base": "/µL", "units": COUNT_FACTORS},
    "PLATELETS": {"base": "/µL", "units": COUNT_FACTORS},
    "NEUTROPHILS": {"base": "%", "units": {"%": 1.0, "": 1.0}},
    "LYMPHOCYTES": {"base": "%", "units": {"%": 1.0, "": 1.0}},
    "MONOCYTES": {"base": "%", "units": {"%": 1.0, "": 1.0}},
    "EOSINOPHILS": {"base": "%", "units": {"%": 1.0, "": 1.0}},
    "BASOPHILS": {"base": "%", "units": {"%": 1.0, "": 1.0}},
    "MCV": {"base": "fL", "units": {"fl": 1.0, "femtoliter": 1.0}},
    "MCH": {"base": "pg", "units": {"pg": 1.0}},
    "MCHC": {"base": "g/dL", "units": {"g/dl": 1.0, "g/l": 0.1}},
    "RDW": {"base": "%", "units": {"%": 1.0}},
    "ESR": {"base": "mm/hr", "units": {"mm/hr": 1.0, "mm/h": 1.0}},
    "CRP": {"base": "mg/L", "units": {"mg/l": 1.0, "mg/dl": 10.0}},
    "GLUCOSE": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 18.0182, "g/l": 100.0}},
    "HBA1C": {"base": "%", "units": {"%": 1.0, "mmol/mol": 1.0, "": 1.0}},
    "TOTAL_CHOLESTEROL": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 38.67}},
    "LDL": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 38.67}},
    "HDL": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 38.67}},
    "TRIGLYCERIDES": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 88.57}},
    "URIC_ACID": {"base": "mg/dL", "units": {"mg/dl": 1.0, "µmol/l": 0.0168, "umol/l": 0.0168}},
    "CREATININE": {"base": "mg/dL", "units": {"mg/dl": 1.0, "µmol/l": 0.0113, "umol/l": 0.0113}},
    "UREA": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 6.006}},
    "BUN": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 2.8}},
    "EGFR": {"base": "mL/min/1.73m2", "units": {"ml/min/1.73m2": 1.0, "ml/min": 1.0}},
    "SODIUM": {"base": "mmol/L", "units": {"mmol/l": 1.0, "meq/l": 1.0}},
    "POTASSIUM": {"base": "mmol/L", "units": {"mmol/l": 1.0, "meq/l": 1.0}},
    "CHLORIDE": {"base": "mmol/L", "units": {"mmol/l": 1.0, "meq/l": 1.0}},
    "CALCIUM": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 4.008}},
    "PHOSPHORUS": {"base": "mg/dL", "units": {"mg/dl": 1.0, "mmol/l": 3.097}},
    "BILIRUBIN_TOTAL": {"base": "mg/dL", "units": {"mg/dl": 1.0, "µmol/l": 0.0585, "umol/l": 0.0585}},
    "BILIRUBIN_DIRECT": {"base": "mg/dL", "units": {"mg/dl": 1.0, "µmol/l": 0.0585, "umol/l": 0.0585}},
    "AST": {"base": "U/L", "units": {"u/l": 1.0, "iu/l": 1.0, "µkat/l": 60.0, "ukat/l": 60.0}},
    "ALT": {"base": "U/L", "units": {"u/l": 1.0, "iu/l": 1.0, "µkat/l": 60.0, "ukat/l": 60.0}},
    "ALP": {"base": "U/L", "units": {"u/l": 1.0, "iu/l": 1.0, "µkat/l": 60.0, "ukat/l": 60.0}},
    "GGT": {"base": "U/L", "units": {"u/l": 1.0, "iu/l": 1.0, "µkat/l": 60.0, "ukat/l": 60.0}},
    "TOTAL_PROTEIN": {"base": "g/dL", "units": {"g/dl": 1.0, "g/l": 0.1}},
    "ALBUMIN": {"base": "g/dL", "units": {"g/dl": 1.0, "g/l": 0.1}},
    "GLOBULIN": {"base": "g/dL", "units": {"g/dl": 1.0, "g/l": 0.1}},
    "TSH": {"base": "mIU/L", "units": {"miu/l": 1.0, "µiu/ml": 1.0, "uiu/ml": 1.0, "miu/ml": 1.0}},
    "T3": {"base": "ng/dL", "units": {"ng/dl": 1.0, "ng/ml": 100.0, "pg/ml": 0.1}},
    "T4": {"base": "µg/dL", "units": {"µg/dl": 1.0, "ug/dl": 1.0, "µg/l": 0.1, "nmol/l": 0.0777}},
    "VITAMIN_D": {"base": "ng/mL", "units": {"ng/ml": 1.0, "nmol/l": 0.4}},
    "VITAMIN_B12": {"base": "pg/mL", "units": {"pg/ml": 1.0, "pmol/l": 0.738}},
    "FERRITIN": {"base": "ng/mL", "units": {"ng/ml": 1.0, "µg/l": 1.0, "ug/l": 1.0}},
    "IRON": {"base": "µg/dL", "units": {"µg/dl": 1.0, "ug/dl": 1.0, "µmol/l": 5.587, "umol/l": 5.587}},
    "PT_INR": {"base": "ratio", "units": {"ratio": 1.0, "": 1.0}},
}


def unit_family(unit: Optional[str]) -> Optional[str]:
    u = canonical_unit(unit)
    if not u:
        return None
    if u in COUNT_FACTORS:
        return "COUNT"
    if u == "%":
        return "PERCENT"
    if u in ("ratio", "index"):
        return "RATIO"
    if "/" in u:
        return u.split("/", 1)[1]
    return None


def convert_to_base(value: float, unit: Optional[str], analyte: Optional[str]) -> Optional[float]:
    """Convert a value to the analyte's comparison unit.

    Returns ``None`` when the unit is missing or cannot be converted safely.
    """
    if value is None:
        return None
    u = canonical_unit(unit)
    if not u:
        return None
    rule = ANALYTE_RULES.get((analyte or "").upper())
    if rule:
        factor = rule["units"].get(u)
        if factor is not None:
            return value * factor
        # Fall through to count handling for count-like analytes.
    if u in COUNT_FACTORS:
        return value * COUNT_FACTORS[u]
    return None


def units_compatible(unit_a: Optional[str], unit_b: Optional[str], analyte: Optional[str]) -> bool:
    """True when two units can be compared after conversion."""
    ua = canonical_unit(unit_a)
    ub = canonical_unit(unit_b)
    if not ua or not ub:
        return False
    if ua == ub:
        return True
    rule = ANALYTE_RULES.get((analyte or "").upper())
    if rule:
        return ua in rule["units"] and ub in rule["units"]
    return ua in COUNT_FACTORS and ub in COUNT_FACTORS


def looks_like_unit(token: str) -> bool:
    """Heuristic: does this token look like a laboratory unit?"""
    if not token:
        return False
    t = canonical_unit(token)
    if not t:
        return False
    if t in ("%", "fl", "pg", "ratio", "index", "mm/hr"):
        return True
    if t in COUNT_FACTORS:
        return True
    if "/" in t:
        return True
    # 10^3 and 10^6 are sometimes printed without the denominator.
    if re.fullmatch(r"x?10\^[369]", t):
        return True
    return False
