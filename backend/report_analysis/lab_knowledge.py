"""General laboratory knowledge used by the blood-report interpreter.

This module contains *general* medical information about common laboratory
parameters.  It never contains a measured value, a patient-specific result or a
diagnosis.  Every statement is phrased as a possibility so the report can
explain a value without claiming that the person has a disease.

The interpreter is deliberately deterministic.  A fixed knowledge base gives
reproducible output, has no network dependency, and cannot silently invent a
value.  Any optional language-model enrichment would only be allowed to rewrite
wording, never the measured values or the HIGH/LOW/NORMAL status.
"""


def _abn(indicates, reasons, next_steps, significance=None):
    return {
        "indicates": indicates,
        "reasons": list(reasons),
        "next_steps": list(next_steps),
        "significance": significance or indicates,
    }


GENERIC_HIGH = _abn(
    indicates=(
        "This value is higher than the reference range printed on the report. "
        "An isolated out-of-range value does not confirm a specific disease."
    ),
    reasons=[
        "Normal laboratory variation or a temporary change",
        "A medical condition or medication that can affect this parameter",
        "Differences between the laboratory reference range and other ranges",
    ],
    next_steps=[
        "Discuss the result with a qualified healthcare professional.",
        "Ask whether the test should be repeated or checked with additional tests.",
        "Correlate the value with symptoms, medical history and examination.",
    ],
)

GENERIC_LOW = _abn(
    indicates=(
        "This value is lower than the reference range printed on the report. "
        "An isolated out-of-range value does not confirm a specific disease."
    ),
    reasons=[
        "Normal laboratory variation or a temporary change",
        "A medical condition or medication that can affect this parameter",
        "Differences between the laboratory reference range and other ranges",
    ],
    next_steps=[
        "Discuss the result with a qualified healthcare professional.",
        "Ask whether the test should be repeated or checked with additional tests.",
        "Correlate the value with symptoms, medical history and examination.",
    ],
)

GENERIC_UNKNOWN = _abn(
    indicates=(
        "A reliable interpretation cannot be produced because the value, unit or "
        "reference range could not be confirmed from the uploaded document."
    ),
    reasons=[
        "The reference range was not detected or was unclear in the OCR text",
        "The unit was missing or could not be matched to this test",
        "The test name may have been recognised incorrectly",
    ],
    next_steps=[
        "Check the original laboratory report and confirm the value, unit and range.",
        "Ask the laboratory or a healthcare professional to verify the result.",
        "Do not treat this value as normal or abnormal until it is verified.",
    ],
)


def _entry(
    display_name,
    category,
    aliases,
    about,
    high=None,
    low=None,
    doctor="a qualified healthcare professional",
    weight=5,
    critical_high=None,
    critical_low=None,
    normal_note=None,
):
    return {
        "display_name": display_name,
        "category": category,
        "aliases": list(aliases),
        "about": about,
        "high": high or GENERIC_HIGH,
        "low": low or GENERIC_LOW,
        "doctor": doctor,
        "weight": weight,
        "critical_high": critical_high,
        "critical_low": critical_low,
        "normal_note": normal_note or f"{display_name} is within the reference range printed on the report.",
    }


PARAMETERS = {
    # ------------------------------------------------------------------
    # Hematology
    # ------------------------------------------------------------------
    "HEMOGLOBIN": _entry(
        "Hemoglobin",
        "Hematology",
        ["hemoglobin", "haemoglobin", "hgb", "hb"],
        "Hemoglobin is the oxygen-carrying protein in red blood cells. A low value can reduce oxygen delivery to the body.",
        doctor="a general physician or hematologist",
        weight=9,
        critical_low=7.0,
        critical_high=20.0,
        high=_abn(
            indicates=(
                "A high hemoglobin can be seen with dehydration, chronic low oxygen levels, "
                "smoking, high altitude, or a primary blood disorder. It is not a diagnosis by itself."
            ),
            reasons=[
                "Dehydration or reduced fluid intake",
                "Chronic lung disease, smoking or high altitude",
                "A bone-marrow condition that increases red cell production",
            ],
            next_steps=[
                "Discuss the result with a doctor, especially if you smoke or have breathing problems.",
                "A repeat complete blood count and hydration review may be considered.",
                "Further testing may be arranged if the value remains high.",
            ],
        ),
        low=_abn(
            indicates=(
                "A low hemoglobin is called anemia. Anemia is a finding, not a diagnosis; "
                "it has many possible causes that a clinician can evaluate."
            ),
            reasons=[
                "Iron deficiency, vitamin B12 or folate deficiency",
                "Blood loss, including menstrual or gastrointestinal loss",
                "Chronic infection, inflammation, kidney disease or another underlying condition",
                "A laboratory or hydration-related variation",
            ],
            next_steps=[
                "Discuss the result with a doctor, especially if you feel tired, breathless or pale.",
                "Depending on the clinical context, a doctor may consider iron studies, ferritin, vitamin B12 and folate testing.",
                "A repeat complete blood count and review of symptoms may be appropriate.",
                "Seek prompt care for severe weakness, chest pain, fainting or very low values.",
            ],
        ),
    ),
    "HEMATOCRIT": _entry(
        "Hematocrit (PCV)",
        "Hematology",
        ["hematocrit", "haematocrit", "packed cell volume", "pcv", "hct"],
        "Hematocrit (also called PCV) is the percentage of blood volume occupied by red blood cells.",
        doctor="a general physician or hematologist",
        weight=8,
        critical_low=20.0,
        critical_high=60.0,
        high=_abn(
            indicates="A high hematocrit can accompany dehydration or increased red cell production.",
            reasons=["Dehydration", "Chronic low oxygen levels or smoking", "A blood disorder that increases red cells"],
            next_steps=[
                "Review fluid intake and discuss the result with a doctor.",
                "A repeat CBC may be considered to confirm the finding.",
            ],
        ),
        low=_abn(
            indicates="A low hematocrit can accompany anemia or fluid overload.",
            reasons=["Anemia from iron, B12 or folate deficiency", "Blood loss", "Fluid overload or pregnancy-related dilution"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A complete blood count and iron studies may be considered depending on the context.",
            ],
        ),
    ),
    "RBC": _entry(
        "Red Blood Cell Count",
        "Hematology",
        ["red blood cell count", "red blood cells", "rbc", "erythrocyte count", "erythrocytes"],
        "The red blood cell count measures the number of oxygen-carrying red cells in a volume of blood.",
        doctor="a general physician or hematologist",
        weight=7,
        high=_abn(
            indicates="A high red cell count can be seen with dehydration, chronic hypoxia or a blood disorder.",
            reasons=["Dehydration", "Smoking or chronic lung disease", "A bone-marrow condition"],
            next_steps=["Discuss the result with a doctor.", "A repeat CBC and review of hydration may be considered."],
        ),
        low=_abn(
            indicates="A low red cell count can accompany anemia or blood loss.",
            reasons=["Iron, B12 or folate deficiency", "Blood loss", "Chronic disease or bone-marrow suppression"],
            next_steps=["Discuss the result with a doctor.", "A CBC with iron studies may be considered depending on the context."],
        ),
    ),
    "WBC": _entry(
        "White Blood Cell Count",
        "Hematology",
        ["white blood cell count", "white blood cells", "total leucocyte count", "total leukocyte count", "wbc", "tlc", "leukocyte count"],
        "White blood cells help the body fight infection and respond to inflammation.",
        doctor="a general physician",
        weight=8,
        critical_high=30000.0,
        critical_low=2000.0,
        high=_abn(
            indicates=(
                "A high white cell count can be associated with infection, inflammation, "
                "physical stress or, less commonly, a blood disorder. It does not confirm any one cause."
            ),
            reasons=[
                "Bacterial or other infection",
                "Inflammation, injury or physical stress",
                "Steroid medication or a blood disorder",
            ],
            next_steps=[
                "Discuss the result with a doctor, especially if you have fever, pain or other symptoms.",
                "The white cell differential and clinical examination help interpret the count.",
                "A repeat CBC may be considered after the acute illness resolves.",
            ],
        ),
        low=_abn(
            indicates="A low white cell count can be seen with viral illness, medication effects or reduced bone-marrow production.",
            reasons=["Viral infection", "Medication or treatment effect", "Autoimmune or bone-marrow condition"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A repeat CBC with differential and review of medicines may be appropriate.",
                "Seek prompt care for fever with a very low white cell count.",
            ],
        ),
    ),
    "PLATELETS": _entry(
        "Platelet Count",
        "Hematology",
        ["platelet count", "platelets", "plt"],
        "Platelets are cell fragments that help blood clot. Counts are usually reported per microliter (/µL) or as thousands per microliter.",
        doctor="a general physician or hematologist",
        weight=9,
        critical_low=50000.0,
        critical_high=1000000.0,
        high=_abn(
            indicates=(
                "A high platelet count can be reactive (for example with infection, inflammation "
                "or iron deficiency) or due to a primary blood condition. The actual count and "
                "the laboratory range should guide interpretation."
            ),
            reasons=["Infection, inflammation or recent surgery", "Iron deficiency", "A primary bone-marrow condition"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A repeat CBC and review for infection or inflammation may be considered.",
                "Further evaluation may be arranged if the count remains high.",
            ],
        ),
        low=_abn(
            indicates=(
                "A low platelet count can increase bleeding risk. It can be seen with viral illness, "
                "medication effects, immune conditions or reduced bone-marrow production."
            ),
            reasons=["Viral infection or recent illness", "Medication effect", "Immune thrombocytopenia or bone-marrow condition"],
            next_steps=[
                "Discuss the result with a doctor, especially if you notice bruising or bleeding.",
                "A repeat CBC and peripheral smear may be considered.",
                "Seek prompt care for bleeding that does not stop or a very low count.",
            ],
        ),
    ),
    "MCV": _entry(
        "MCV (Mean Corpuscular Volume)",
        "Hematology",
        ["mean corpuscular volume", "mcv"],
        "MCV describes the average size of red blood cells and helps classify anemia.",
        doctor="a general physician or hematologist",
        weight=6,
        high=_abn(
            indicates="A high MCV means red cells are larger than usual. It can accompany vitamin B12 or folate deficiency, alcohol use or liver disease.",
            reasons=["Vitamin B12 or folate deficiency", "Alcohol use or liver disease", "Some medications or thyroid conditions"],
            next_steps=["Discuss the result with a doctor.", "Vitamin B12 and folate testing may be considered depending on the context."],
        ),
        low=_abn(
            indicates="A low MCV means red cells are smaller than usual. It can accompany iron deficiency or an inherited hemoglobin condition.",
            reasons=["Iron deficiency", "Thalassemia trait or another inherited condition", "Chronic inflammation"],
            next_steps=["Discuss the result with a doctor.", "Iron studies and a blood film may be considered."],
        ),
    ),
    "MCH": _entry(
        "MCH",
        "Hematology",
        ["mean corpuscular hemoglobin", "mch"],
        "MCH describes the average amount of hemoglobin in each red blood cell.",
        doctor="a general physician or hematologist",
        weight=5,
        high=_abn(
            indicates="A high MCH can accompany larger red cells, such as in B12 or folate deficiency.",
            reasons=["Vitamin B12 or folate deficiency", "Alcohol use or liver disease", "Laboratory variation"],
            next_steps=["Discuss the result with a doctor.", "Review of MCV and vitamin levels may be considered."],
        ),
        low=_abn(
            indicates="A low MCH can accompany iron deficiency or an inherited hemoglobin condition.",
            reasons=["Iron deficiency", "Thalassemia trait", "Chronic inflammation"],
            next_steps=["Discuss the result with a doctor.", "Iron studies and a blood film may be considered."],
        ),
    ),
    "MCHC": _entry(
        "MCHC",
        "Hematology",
        ["mean corpuscular hemoglobin concentration", "mchc"],
        "MCHC describes the average concentration of hemoglobin inside red blood cells.",
        doctor="a general physician or hematologist",
        weight=4,
    ),
    "RDW": _entry(
        "RDW",
        "Hematology",
        ["red cell distribution width", "rdw"],
        "RDW describes how much red blood cell sizes vary. A higher value means more variation.",
        doctor="a general physician or hematologist",
        weight=4,
        high=_abn(
            indicates="A high RDW can be seen when red cells vary in size, as in nutritional deficiency or after blood loss.",
            reasons=["Iron, B12 or folate deficiency", "Recent blood loss", "A mixed or recovering anemia"],
            next_steps=["Discuss the result with a doctor.", "Review alongside hemoglobin, MCV and iron studies."],
        ),
    ),
    "NEUTROPHILS": _entry(
        "Neutrophils",
        "Hematology",
        ["neutrophils", "neutrophil"],
        "Neutrophils are a type of white blood cell that responds to bacterial infection and inflammation.",
        doctor="a general physician",
        weight=6,
        high=_abn(
            indicates="A high neutrophil count can accompany bacterial infection, inflammation or physical stress.",
            reasons=["Bacterial infection", "Inflammation or injury", "Steroid medication or stress"],
            next_steps=["Discuss the result with a doctor.", "Correlate with fever, symptoms and the total white cell count."],
        ),
        low=_abn(
            indicates="A low neutrophil count can be seen with viral illness, medication effects or reduced bone-marrow production.",
            reasons=["Viral infection", "Medication effect", "Bone-marrow or autoimmune condition"],
            next_steps=["Discuss the result with a doctor.", "A repeat CBC with differential may be considered.", "Seek prompt care for fever with a very low count."],
        ),
    ),
    "LYMPHOCYTES": _entry(
        "Lymphocytes",
        "Hematology",
        ["lymphocytes", "lymphocyte"],
        "Lymphocytes are white blood cells involved in immune responses, including responses to viral infection.",
        doctor="a general physician",
        weight=5,
        high=_abn(
            indicates="A high lymphocyte count can accompany viral infection or other immune responses.",
            reasons=["Viral infection", "Immune or inflammatory condition", "A blood condition (less common)"],
            next_steps=["Discuss the result with a doctor.", "Correlate with symptoms and the total white cell count."],
        ),
        low=_abn(
            indicates="A low lymphocyte count can be seen with stress, steroid medication or some infections.",
            reasons=["Physical stress or steroid medication", "Viral illness", "Immune or bone-marrow condition"],
            next_steps=["Discuss the result with a doctor.", "A repeat CBC may be considered if the finding persists."],
        ),
    ),
    "MONOCYTES": _entry(
        "Monocytes",
        "Hematology",
        ["monocytes", "monocyte"],
        "Monocytes are white blood cells involved in clearing debris and responding to inflammation.",
        doctor="a general physician",
        weight=4,
    ),
    "EOSINOPHILS": _entry(
        "Eosinophils",
        "Hematology",
        ["eosinophils", "eosinophil"],
        "Eosinophils are white blood cells associated with allergic responses, asthma and some infections.",
        doctor="a general physician",
        weight=4,
        high=_abn(
            indicates="A high eosinophil count can accompany allergy, asthma or a parasitic infection.",
            reasons=["Allergic condition or asthma", "Parasitic infection", "Medication reaction"],
            next_steps=["Discuss the result with a doctor.", "Review allergy symptoms, travel history and medicines."],
        ),
    ),
    "BASOPHILS": _entry(
        "Basophils",
        "Hematology",
        ["basophils", "basophil"],
        "Basophils are a small population of white blood cells involved in allergic and inflammatory responses.",
        doctor="a general physician",
        weight=3,
    ),
    "ESR": _entry(
        "ESR",
        "Inflammation",
        ["erythrocyte sedimentation rate", "esr"],
        "ESR is a general marker of inflammation. It is not specific to any one condition.",
        doctor="a general physician",
        weight=5,
        high=_abn(
            indicates="A high ESR can accompany infection, inflammation, anemia or an autoimmune condition.",
            reasons=["Infection or inflammation", "Anemia", "Autoimmune or other chronic condition"],
            next_steps=["Discuss the result with a doctor.", "Correlate with symptoms and other inflammatory markers such as CRP."],
        ),
    ),
    "CRP": _entry(
        "CRP",
        "Inflammation",
        ["c-reactive protein", "c reactive protein", "crp"],
        "CRP is a protein that rises with inflammation or infection.",
        doctor="a general physician",
        weight=6,
        high=_abn(
            indicates="A high CRP can accompany infection, inflammation or tissue injury. It does not identify the cause.",
            reasons=["Bacterial or viral infection", "Inflammation or injury", "Another acute or chronic condition"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside symptoms, WBC and other tests."],
        ),
    ),

    # ------------------------------------------------------------------
    # Metabolic
    # ------------------------------------------------------------------
    "GLUCOSE": _entry(
        "Glucose",
        "Metabolic",
        ["fasting blood sugar", "fasting glucose", "post prandial blood sugar", "postprandial glucose", "blood sugar", "random glucose", "glucose", "sugar", "fbs", "ppbs", "rbs"],
        "Glucose is the main sugar in the blood. Fasting and post-meal values are interpreted against different reference ranges.",
        doctor="a general physician or endocrinologist",
        weight=8,
        critical_high=300.0,
        critical_low=50.0,
        high=_abn(
            indicates=(
                "A high glucose value can occur with diabetes, pre-diabetes, acute illness, stress "
                "or some medications. One elevated reading is not enough to diagnose diabetes."
            ),
            reasons=["Diabetes or impaired glucose tolerance", "Acute illness, stress or steroid medication", "Food or drink shortly before the test"],
            next_steps=[
                "Discuss the result with a doctor.",
                "Confirmatory testing such as fasting glucose, HbA1c or an oral glucose tolerance test may be appropriate.",
                "Seek prompt care for very high glucose with thirst, vomiting or drowsiness.",
            ],
        ),
        low=_abn(
            indicates="A low glucose value can occur with prolonged fasting, some medications or an underlying metabolic condition.",
            reasons=["Prolonged fasting or missed meals", "Diabetes medication effect", "Hormonal or liver condition"],
            next_steps=[
                "Discuss the result with a doctor.",
                "If you feel shaky, sweaty or confused, treat it as a possible low sugar and seek medical advice promptly.",
                "Review medication timing with the prescribing clinician.",
            ],
        ),
    ),
    "HBA1C": _entry(
        "HbA1c",
        "Metabolic",
        ["glycated hemoglobin", "glycosylated hemoglobin", "hemoglobin a1c", "hba1c", "a1c"],
        "HbA1c reflects average blood glucose over roughly the previous three months.",
        doctor="a general physician or endocrinologist",
        weight=8,
        critical_high=10.0,
        high=_abn(
            indicates="A high HbA1c suggests that average blood glucose has been higher than usual. It can support a diagnosis of pre-diabetes or diabetes when interpreted by a clinician.",
            reasons=["Diabetes or pre-diabetes", "Long-term elevated glucose from another cause", "Laboratory variation"],
            next_steps=["Discuss the result with a doctor.", "Confirmatory testing and a personalised plan may be appropriate."],
        ),
        low=_abn(
            indicates="A low HbA1c can occur with recent blood loss, some anemias or a longer red-cell lifespan change.",
            reasons=["Anemia or recent blood loss", "Laboratory variation", "Other conditions affecting red cells"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside glucose and a complete blood count."],
        ),
    ),
    "TOTAL_CHOLESTEROL": _entry(
        "Total Cholesterol",
        "Lipid profile",
        ["total cholesterol", "cholesterol total", "serum cholesterol", "cholesterol"],
        "Total cholesterol is the sum of the cholesterol carried in different lipoproteins in the blood.",
        doctor="a general physician",
        weight=6,
        high=_abn(
            indicates="A high total cholesterol can contribute to cardiovascular risk over time, especially when other lipid values are also abnormal.",
            reasons=["Diet and lifestyle factors", "Inherited lipid tendency", "Thyroid, liver or kidney conditions"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A full lipid profile (HDL, LDL, triglycerides) is more informative than total cholesterol alone.",
                "General lifestyle measures may be discussed as part of cardiovascular risk assessment.",
            ],
        ),
        low=_abn(
            indicates="A low total cholesterol is often not a concern, but it can be seen with malnutrition, liver disease or an overactive thyroid.",
            reasons=["Malnutrition or low dietary intake", "Liver disease", "Thyroid or other chronic condition"],
            next_steps=["Discuss the result with a doctor if it is unexpected or accompanied by other abnormalities."],
        ),
    ),
    "LDL": _entry(
        "LDL Cholesterol",
        "Lipid profile",
        ["ldl cholesterol", "ldl-c", "low density lipoprotein", "ldl"],
        "LDL cholesterol is often called bad cholesterol because higher levels are associated with cardiovascular risk.",
        doctor="a general physician or cardiologist",
        weight=7,
        high=_abn(
            indicates="A high LDL cholesterol is associated with increased cardiovascular risk over time.",
            reasons=["Diet and lifestyle factors", "Inherited lipid tendency", "Thyroid, liver or kidney conditions"],
            next_steps=[
                "Discuss the result with a doctor.",
                "Cardiovascular risk assessment may be appropriate.",
                "General dietary and lifestyle measures may be discussed.",
            ],
        ),
    ),
    "HDL": _entry(
        "HDL Cholesterol",
        "Lipid profile",
        ["hdl cholesterol", "hdl-c", "high density lipoprotein", "hdl"],
        "HDL cholesterol is often called good cholesterol. Lower levels are associated with higher cardiovascular risk.",
        doctor="a general physician or cardiologist",
        weight=6,
        low=_abn(
            indicates="A low HDL cholesterol is associated with higher cardiovascular risk, especially when other lipids are abnormal.",
            reasons=["Lifestyle factors such as low physical activity", "Inherited lipid tendency", "Metabolic conditions"],
            next_steps=["Discuss the result with a doctor.", "Cardiovascular risk assessment and general lifestyle measures may be discussed."],
        ),
    ),
    "TRIGLYCERIDES": _entry(
        "Triglycerides",
        "Lipid profile",
        ["triglycerides", "triglyceride", "tg"],
        "Triglycerides are a form of fat in the blood. Higher levels can be related to diet, alcohol and metabolic conditions.",
        doctor="a general physician",
        weight=6,
        critical_high=500.0,
        high=_abn(
            indicates="High triglycerides can be associated with cardiovascular and metabolic risk, especially when other lipid values are abnormal.",
            reasons=["Diet high in refined carbohydrates or fat", "Alcohol intake", "Diabetes, thyroid or kidney conditions"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A repeat fasting lipid profile may be considered.",
                "General dietary and lifestyle measures may be discussed.",
            ],
        ),
    ),
    "URIC_ACID": _entry(
        "Uric Acid",
        "Metabolic",
        ["uric acid", "serum uric acid", "urate"],
        "Uric acid is a waste product formed when the body breaks down purines. High levels can be associated with gout.",
        doctor="a general physician",
        weight=5,
        high=_abn(
            indicates="A high uric acid can be associated with gout, kidney handling of uric acid or lifestyle factors. It does not by itself confirm gout.",
            reasons=["Diet or alcohol intake", "Kidney function or dehydration", "Medication or metabolic factors"],
            next_steps=["Discuss the result with a doctor, especially if you have joint pain or swelling.", "Repeat testing and clinical correlation may be appropriate."],
        ),
    ),

    # ------------------------------------------------------------------
    # Kidney function
    # ------------------------------------------------------------------
    "CREATININE": _entry(
        "Creatinine",
        "Kidney function",
        ["serum creatinine", "creatinine", "creat"],
        "Creatinine is a waste product normally filtered by the kidneys. It is usually reported in mg/dL.",
        doctor="a general physician or nephrologist",
        weight=9,
        critical_high=3.0,
        high=_abn(
            indicates="A high creatinine can suggest reduced kidney filtration, dehydration or another condition affecting the kidneys. It is not a diagnosis by itself.",
            reasons=["Dehydration or reduced fluid intake", "Reduced kidney function", "Kidney obstruction, muscle injury or some medications"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A repeat creatinine, eGFR, urea and urinalysis may be considered.",
                "Review medicines and hydration with a clinician.",
            ],
        ),
        low=_abn(
            indicates="A low creatinine is often related to low muscle mass and may not be a concern, but it can occur with other conditions.",
            reasons=["Low muscle mass", "Pregnancy", "Liver or nutritional factors"],
            next_steps=["Discuss the result with a doctor if it is unexpected or accompanied by other abnormalities."],
        ),
    ),
    "UREA": _entry(
        "Urea",
        "Kidney function",
        ["blood urea", "serum urea", "urea"],
        "Urea is a waste product formed from protein breakdown and cleared by the kidneys.",
        doctor="a general physician or nephrologist",
        weight=6,
        high=_abn(
            indicates="A high urea can be seen with dehydration, reduced kidney function, a high-protein intake or gastrointestinal bleeding.",
            reasons=["Dehydration", "Reduced kidney function", "High protein intake or gastrointestinal bleeding"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside creatinine and eGFR."],
        ),
    ),
    "BUN": _entry(
        "Blood Urea Nitrogen",
        "Kidney function",
        ["blood urea nitrogen", "bun"],
        "Blood urea nitrogen measures the nitrogen portion of urea and is used to assess kidney function and hydration.",
        doctor="a general physician or nephrologist",
        weight=6,
        high=_abn(
            indicates="A high BUN can be seen with dehydration, reduced kidney function, a high-protein intake or gastrointestinal bleeding.",
            reasons=["Dehydration", "Reduced kidney function", "High protein intake or gastrointestinal bleeding"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside creatinine and eGFR."],
        ),
    ),
    "EGFR": _entry(
        "eGFR",
        "Kidney function",
        ["estimated glomerular filtration rate", "egfr", "gfr"],
        "eGFR estimates how well the kidneys filter waste. A lower value suggests reduced kidney function.",
        doctor="a general physician or nephrologist",
        weight=9,
        critical_low=30.0,
        low=_abn(
            indicates="A low eGFR suggests reduced kidney filtration. The value should be interpreted with age, creatinine and clinical context.",
            reasons=["Acute or chronic kidney disease", "Dehydration", "Medication effect or another condition"],
            next_steps=["Discuss the result with a doctor.", "Repeat kidney function tests and urinalysis may be considered."],
        ),
    ),
    "SODIUM": _entry(
        "Sodium",
        "Electrolytes",
        ["serum sodium", "sodium", "na+"],
        "Sodium is an electrolyte that helps regulate fluid balance and nerve and muscle function.",
        doctor="a general physician",
        weight=9,
        critical_low=125.0,
        critical_high=155.0,
        high=_abn(
            indicates="A high sodium can be associated with dehydration or a fluid-balance problem.",
            reasons=["Dehydration or reduced water intake", "Fluid loss", "Hormonal or kidney condition"],
            next_steps=["Discuss the result with a doctor.", "Repeat electrolytes and review hydration may be appropriate."],
        ),
        low=_abn(
            indicates="A low sodium can be associated with fluid imbalance, medications or another condition.",
            reasons=["Excess fluid intake or fluid retention", "Medication effect", "Kidney, thyroid or hormonal condition"],
            next_steps=["Discuss the result with a doctor.", "Repeat electrolytes and review medicines may be appropriate."],
        ),
    ),
    "POTASSIUM": _entry(
        "Potassium",
        "Electrolytes",
        ["serum potassium", "potassium", "k+"],
        "Potassium is an electrolyte that is important for heart rhythm and muscle function.",
        doctor="a general physician",
        weight=10,
        critical_low=2.5,
        critical_high=6.0,
        high=_abn(
            indicates="A high potassium can affect heart rhythm and should be reviewed promptly when values are significantly raised.",
            reasons=["Kidney function impairment", "Some medications", "Cell breakdown or a laboratory artefact from a difficult sample"],
            next_steps=[
                "Discuss the result promptly with a doctor.",
                "A repeat potassium and kidney function test may be appropriate.",
                "Seek urgent care for muscle weakness, palpitations or a very high value.",
            ],
        ),
        low=_abn(
            indicates="A low potassium can affect heart rhythm and muscle function.",
            reasons=["Vomiting, diarrhea or fluid loss", "Diuretic medication", "Kidney or hormonal condition"],
            next_steps=[
                "Discuss the result with a doctor.",
                "A repeat electrolyte panel may be appropriate.",
                "Seek prompt care for severe weakness, cramps or palpitations.",
            ],
        ),
    ),
    "CHLORIDE": _entry(
        "Chloride",
        "Electrolytes",
        ["serum chloride", "chloride", "cl-"],
        "Chloride is an electrolyte that helps maintain acid-base and fluid balance.",
        doctor="a general physician",
        weight=5,
    ),
    "CALCIUM": _entry(
        "Calcium",
        "Electrolytes",
        ["serum calcium", "calcium", "ca++"],
        "Calcium is important for bones, nerve function, muscle contraction and blood clotting.",
        doctor="a general physician",
        weight=7,
        critical_low=7.0,
        critical_high=12.0,
        high=_abn(
            indicates="A high calcium can be associated with parathyroid, bone, kidney or other conditions.",
            reasons=["Parathyroid or vitamin D related condition", "Bone or kidney condition", "Medication effect"],
            next_steps=["Discuss the result with a doctor.", "Repeat calcium and related tests may be considered."],
        ),
        low=_abn(
            indicates="A low calcium can be associated with vitamin D deficiency, kidney or parathyroid conditions.",
            reasons=["Vitamin D deficiency", "Kidney or parathyroid condition", "Low dietary intake or absorption problem"],
            next_steps=["Discuss the result with a doctor.", "Vitamin D and related tests may be considered."],
        ),
    ),
    "PHOSPHORUS": _entry(
        "Phosphorus",
        "Electrolytes",
        ["serum phosphorus", "inorganic phosphorus", "phosphate", "phosphorus"],
        "Phosphorus is a mineral involved in bone health and energy metabolism.",
        doctor="a general physician",
        weight=4,
    ),

    # ------------------------------------------------------------------
    # Liver function
    # ------------------------------------------------------------------
    "BILIRUBIN_TOTAL": _entry(
        "Total Bilirubin",
        "Liver function",
        ["total bilirubin", "bilirubin total", "serum bilirubin", "bilirubin"],
        "Bilirubin is a yellow pigment produced when red blood cells break down. The liver processes it.",
        doctor="a general physician or gastroenterologist",
        weight=7,
        critical_high=3.0,
        high=_abn(
            indicates="A high total bilirubin can accompany liver conditions, bile-duct problems or increased red-cell breakdown. Clinical context is essential.",
            reasons=["Liver or bile-duct condition", "Increased red-cell breakdown", "An inherited bilirubin-processing pattern"],
            next_steps=["Discuss the result with a doctor.", "Liver function tests and clinical examination may be appropriate."],
        ),
    ),
    "BILIRUBIN_DIRECT": _entry(
        "Direct Bilirubin",
        "Liver function",
        ["direct bilirubin", "bilirubin direct", "conjugated bilirubin"],
        "Direct bilirubin is the portion of bilirubin that has been processed by the liver.",
        doctor="a general physician or gastroenterologist",
        weight=6,
        high=_abn(
            indicates="A high direct bilirubin can accompany bile-flow or liver-processing problems.",
            reasons=["Bile-duct obstruction", "Liver condition", "Medication effect"],
            next_steps=["Discuss the result with a doctor.", "Liver and bile-duct evaluation may be considered."],
        ),
    ),
    "AST": _entry(
        "SGOT (AST)",
        "Liver function",
        ["aspartate aminotransferase", "aspartate transaminase", "sgot", "ast"],
        "AST is an enzyme found in the liver, heart and muscle. A high level can indicate tissue irritation.",
        doctor="a general physician or gastroenterologist",
        weight=6,
        high=_abn(
            indicates="A high AST can accompany liver irritation, muscle injury or other tissue damage.",
            reasons=["Liver condition", "Muscle injury or strenuous exercise", "Medication or alcohol effect"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside ALT, bilirubin and clinical context."],
        ),
    ),
    "ALT": _entry(
        "SGPT (ALT)",
        "Liver function",
        ["alanine aminotransferase", "alanine transaminase", "sgpt", "alt"],
        "ALT is an enzyme found mainly in the liver. A high level can indicate liver irritation.",
        doctor="a general physician or gastroenterologist",
        weight=6,
        high=_abn(
            indicates="A high ALT can accompany liver irritation or inflammation.",
            reasons=["Fatty liver or other liver condition", "Alcohol or medication effect", "Viral hepatitis or another infection"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside AST, bilirubin and clinical context."],
        ),
    ),
    "ALP": _entry(
        "ALP",
        "Liver function",
        ["alkaline phosphatase", "alp"],
        "Alkaline phosphatase is an enzyme found in the liver, bile ducts and bone.",
        doctor="a general physician or gastroenterologist",
        weight=5,
        high=_abn(
            indicates="A high ALP can accompany bile-duct, liver or bone conditions.",
            reasons=["Bile-duct or liver condition", "Bone growth or bone condition", "Medication effect"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside GGT, bilirubin and clinical context."],
        ),
    ),
    "GGT": _entry(
        "GGT",
        "Liver function",
        ["gamma glutamyl transferase", "gamma glutamyl transpeptidase", "gamma gt", "ggt"],
        "GGT is an enzyme found in the liver and bile ducts. It can rise with liver or bile-duct irritation.",
        doctor="a general physician or gastroenterologist",
        weight=5,
        high=_abn(
            indicates="A high GGT can accompany liver or bile-duct irritation and can be affected by alcohol or medications.",
            reasons=["Alcohol intake", "Liver or bile-duct condition", "Medication effect"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside other liver tests."],
        ),
    ),
    "TOTAL_PROTEIN": _entry(
        "Total Protein",
        "Liver function",
        ["total protein", "serum total protein"],
        "Total protein measures albumin and globulin together. It reflects nutrition, liver and immune status.",
        doctor="a general physician",
        weight=4,
    ),
    "ALBUMIN": _entry(
        "Albumin",
        "Liver function",
        ["serum albumin", "albumin"],
        "Albumin is a protein made by the liver. It helps maintain fluid balance and carries substances in the blood.",
        doctor="a general physician",
        weight=5,
        high=_abn(
            indicates="A high albumin is often related to dehydration.",
            reasons=["Dehydration", "Laboratory variation", "Other fluid-balance change"],
            next_steps=["Review hydration and discuss the result with a doctor."],
        ),
        low=_abn(
            indicates="A low albumin can accompany liver, kidney, nutritional or inflammatory conditions.",
            reasons=["Liver or kidney condition", "Nutritional factors", "Inflammation or infection"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside liver and kidney tests."],
        ),
    ),
    "GLOBULIN": _entry(
        "Globulin",
        "Liver function",
        ["serum globulin", "globulin"],
        "Globulin is a group of proteins involved in immunity and transport.",
        doctor="a general physician",
        weight=3,
    ),
    "PT_INR": _entry(
        "PT/INR",
        "Liver function",
        ["prothrombin time", "pt/inr", "inr", "pt"],
        "PT/INR measures how long blood takes to clot and is influenced by liver function and clotting factors.",
        doctor="a general physician",
        weight=7,
        critical_high=3.0,
        high=_abn(
            indicates="A high INR can indicate a longer clotting time. Clinical interpretation depends on whether the person is on anticoagulant treatment.",
            reasons=["Anticoagulant medication", "Liver condition", "Vitamin K deficiency or another clotting problem"],
            next_steps=["Discuss the result with a doctor.", "Do not change any anticoagulant medicine without medical advice."],
        ),
    ),

    # ------------------------------------------------------------------
    # Thyroid
    # ------------------------------------------------------------------
    "TSH": _entry(
        "TSH",
        "Thyroid",
        ["thyroid stimulating hormone", "tsh"],
        "TSH is a hormone that signals the thyroid gland. It is used as a first-line test of thyroid function.",
        doctor="a general physician or endocrinologist",
        weight=7,
        critical_high=10.0,
        critical_low=0.01,
        high=_abn(
            indicates="A high TSH can be seen when the thyroid is underactive or when thyroid hormone replacement is insufficient.",
            reasons=["Underactive thyroid", "Insufficient thyroid hormone replacement", "Laboratory variation"],
            next_steps=["Discuss the result with a doctor.", "Free T4 testing may be considered for confirmation."],
        ),
        low=_abn(
            indicates="A low TSH can be seen when the thyroid is overactive or when thyroid hormone replacement is excessive.",
            reasons=["Overactive thyroid", "Excessive thyroid hormone replacement", "Other hormone or medication effect"],
            next_steps=["Discuss the result with a doctor.", "Free T3 and free T4 testing may be considered."],
        ),
    ),
    "T3": _entry(
        "T3",
        "Thyroid",
        ["triiodothyronine", "total t3", "free t3", "t3"],
        "T3 is a thyroid hormone involved in metabolism. Free T3 is the active portion.",
        doctor="a general physician or endocrinologist",
        weight=5,
    ),
    "T4": _entry(
        "T4",
        "Thyroid",
        ["thyroxine", "total t4", "free t4", "t4"],
        "T4 is the main thyroid hormone produced by the thyroid gland. Free T4 is the active portion.",
        doctor="a general physician or endocrinologist",
        weight=5,
    ),

    # ------------------------------------------------------------------
    # Vitamins and iron
    # ------------------------------------------------------------------
    "VITAMIN_D": _entry(
        "Vitamin D",
        "Vitamins & iron",
        ["25-hydroxy vitamin d", "25 hydroxy vitamin d", "vitamin d3", "vitamin d", "vit d", "25-oh vitamin d"],
        "Vitamin D supports calcium absorption and bone health. Low levels are common.",
        doctor="a general physician",
        weight=5,
        low=_abn(
            indicates="A low vitamin D can be associated with reduced bone health, low sun exposure or dietary factors.",
            reasons=["Limited sun exposure", "Dietary or absorption factors", "Kidney or liver conditions"],
            next_steps=["Discuss the result with a doctor.", "Confirmatory testing and general lifestyle discussion may be appropriate."],
        ),
    ),
    "VITAMIN_B12": _entry(
        "Vitamin B12",
        "Vitamins & iron",
        ["vitamin b12", "vit b12", "cobalamin", "b12"],
        "Vitamin B12 is needed for red blood cell formation and nerve function.",
        doctor="a general physician",
        weight=5,
        low=_abn(
            indicates="A low vitamin B12 can be associated with anemia and nerve symptoms. It is not a diagnosis by itself.",
            reasons=["Dietary intake, especially a vegan diet", "Absorption problems", "Some medications or gastrointestinal conditions"],
            next_steps=["Discuss the result with a doctor.", "Confirmatory B12 and folate testing may be considered depending on the context."],
        ),
    ),
    "FERRITIN": _entry(
        "Ferritin",
        "Vitamins & iron",
        ["serum ferritin", "ferritin"],
        "Ferritin is a protein that stores iron. A low ferritin usually reflects low iron stores.",
        doctor="a general physician",
        weight=6,
        low=_abn(
            indicates="A low ferritin suggests low iron stores, which can accompany iron deficiency.",
            reasons=["Low dietary iron or increased need", "Blood loss", "Absorption problem"],
            next_steps=["Discuss the result with a doctor.", "Iron studies and clinical correlation may be considered."],
        ),
        high=_abn(
            indicates="A high ferritin can occur with inflammation, infection, liver conditions or iron overload.",
            reasons=["Inflammation or infection", "Liver condition", "Iron overload or another condition"],
            next_steps=["Discuss the result with a doctor.", "Interpret alongside iron studies and inflammatory markers."],
        ),
    ),
    "IRON": _entry(
        "Serum Iron",
        "Vitamins & iron",
        ["serum iron", "iron"],
        "Serum iron measures the amount of iron circulating in the blood at the time of the test.",
        doctor="a general physician",
        weight=5,
        low=_abn(
            indicates="A low serum iron can accompany iron deficiency or inflammation.",
            reasons=["Iron deficiency", "Inflammation or infection", "Dietary or absorption factors"],
            next_steps=["Discuss the result with a doctor.", "Ferritin and iron studies may be considered."],
        ),
        high=_abn(
            indicates="A high serum iron can occur with iron overload, recent iron intake or other conditions.",
            reasons=["Recent iron intake", "Iron overload condition", "Liver or blood condition"],
            next_steps=["Discuss the result with a doctor.", "Repeat fasting iron studies may be considered."],
        ),
    ),
}


CATEGORY_ORDER = [
    "Hematology",
    "Metabolic",
    "Lipid profile",
    "Kidney function",
    "Electrolytes",
    "Liver function",
    "Thyroid",
    "Vitamins & iron",
    "Inflammation",
    "Other",
]


DISCLAIMER = (
    "This interpretation is generated from the laboratory values and reference "
    "ranges extracted from the uploaded report. It is for preliminary information "
    "and education only. Laboratory interpretation is not a definitive diagnosis, "
    "and it cannot replace review by a qualified healthcare professional. Always "
    "confirm values, units and reference ranges with the original laboratory report "
    "and discuss the results with your doctor."
)
