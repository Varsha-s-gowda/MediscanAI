import unittest
from report_analysis.text_cleaner import clean_extracted_text
from report_analysis.reference_parser import parse_reference_range
from report_analysis.medical_extractor import extract_medical_data
from report_analysis.report_summary import analyze_and_compare, generate_findings_summary
from report_analysis.lab_interpreter import interpret_findings

class TestMedicalReportAnalysis(unittest.TestCase):

    def test_hemoglobin_low(self):
        text = "Hemoglobin: 10.2 g/dL (Reference Range: 12.0 - 16.0 g/dL)"
        cleaned = clean_extracted_text(text)
        extracted = extract_medical_data(cleaned)
        analyzed = analyze_and_compare(extracted)
        
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "HEMOGLOBIN")
        self.assertEqual(analyzed[0]["value"], 10.2)
        self.assertEqual(analyzed[0]["status"], "LOW")

    def test_wbc_high(self):
        text = "WBC: 12500 /µL Reference: 4000 - 11000"
        cleaned = clean_extracted_text(text)
        extracted = extract_medical_data(cleaned)
        analyzed = analyze_and_compare(extracted)
        
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "WBC")
        self.assertEqual(analyzed[0]["value"], 12500.0)
        self.assertEqual(analyzed[0]["status"], "HIGH")

    def test_platelets_normal(self):
        text = "Platelets: 2.1 lakh/µL (1.5 - 4.5 lakh/µL)"
        cleaned = clean_extracted_text(text)
        extracted = extract_medical_data(cleaned)
        analyzed = analyze_and_compare(extracted)
        
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "PLATELETS")
        self.assertEqual(analyzed[0]["value"], 2.1)
        self.assertEqual(analyzed[0]["status"], "NORMAL")

    def test_unknown_reference(self):
        text = "Sugar: 125 mg/dL"
        cleaned = clean_extracted_text(text)
        extracted = extract_medical_data(cleaned)
        analyzed = analyze_and_compare(extracted)
        
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["status"], "UNKNOWN")

    def test_metadata_ignored_as_values(self):
        text = "Patient Age: 45 Years\nPhone: 9876543210\nDate: 12/08/2026\nHemoglobin: 14.5 g/dL"
        cleaned = clean_extracted_text(text)
        extracted = extract_medical_data(cleaned)
        
        # Should only match Hemoglobin, ignoring metadata numbers
        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0]["test_name"], "HEMOGLOBIN")

    def test_less_than_range(self):
        range_data = parse_reference_range("< 200")
        self.assertEqual(range_data["reference_high"], 200.0)
        self.assertEqual(range_data["reference_type"], "less_than")

    def test_greater_than_range(self):
        range_data = parse_reference_range("> 40")
        self.assertEqual(range_data["reference_low"], 40.0)
        self.assertEqual(range_data["reference_type"], "greater_than")


class TestLaboratoryValidationAndInterpretation(unittest.TestCase):

    @staticmethod
    def _analyze(text):
        return analyze_and_compare(extract_medical_data(clean_extracted_text(text)))

    def test_platelets_absolute_count_normal(self):
        analyzed = self._analyze("Platelets: 210000 /µL (150000 - 450000 /µL)")
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "PLATELETS")
        self.assertEqual(analyzed[0]["status"], "NORMAL")

    def test_platelets_thousands_unit_normal(self):
        analyzed = self._analyze("Platelets: 210 x10^3/µL (150 - 450 x10^3/µL)")
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "PLATELETS")
        self.assertEqual(analyzed[0]["status"], "NORMAL")

    def test_platelets_comma_separated_absolute_count_normal(self):
        analyzed = self._analyze(
            "Platelets: 210,000 /µL (150,000 - 450,000 /µL)"
        )
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "PLATELETS")
        self.assertEqual(analyzed[0]["value"], 210000.0)
        self.assertEqual(analyzed[0]["status"], "NORMAL")

    def test_unitless_report_still_compares_but_is_flagged(self):
        analyzed = self._analyze("Hemoglobin 9.8 12.0 - 15.0")
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["status"], "LOW")
        self.assertTrue(analyzed[0]["needs_verification"])

    def test_creatinine_percent_unit_is_flagged_not_interpreted(self):
        analyzed = self._analyze("Creatinine: 40 % (0.5 - 1.2 mg/dL)")
        self.assertEqual(len(analyzed), 1)
        finding = analyzed[0]
        self.assertEqual(finding["test_name"], "CREATININE")
        self.assertEqual(finding["status"], "UNKNOWN")
        self.assertTrue(finding["needs_verification"])
        notes = " ".join(finding["verification_notes"]).lower()
        self.assertIn("creatinine", notes)
        self.assertIn("percent", notes)

    def test_hematocrit_with_mass_unit_is_flagged(self):
        analyzed = self._analyze("Hematocrit: 14 g/dL (36 - 46 %)")
        self.assertEqual(len(analyzed), 1)
        self.assertEqual(analyzed[0]["test_name"], "HEMATOCRIT")
        self.assertEqual(analyzed[0]["status"], "UNKNOWN")
        self.assertTrue(analyzed[0]["needs_verification"])

    def test_missing_reference_range_is_not_invented(self):
        analyzed = self._analyze("Creatinine: 0.9 mg/dL")
        self.assertEqual(len(analyzed), 1)
        finding = analyzed[0]
        self.assertEqual(finding["status"], "UNKNOWN")
        self.assertIsNone(finding["reference_low"])
        self.assertIsNone(finding["reference_high"])
        self.assertIsNone(finding["reference_text"])
        self.assertTrue(finding["needs_verification"])

    def test_original_test_name_is_preserved(self):
        analyzed = self._analyze("Haemoglobin: 9.8 g/dL (12.0 - 15.0 g/dL)")
        self.assertEqual(analyzed[0]["test_name"], "HEMOGLOBIN")
        self.assertEqual(analyzed[0]["original_test_name"], "Haemoglobin")

    def test_standalone_reference_header_is_not_a_parameter(self):
        analyzed = self._analyze("Sugar: 125 mg/dL\nReference Range 12.0 - 16.0")
        self.assertEqual(len(analyzed), 1, analyzed)
        finding = analyzed[0]
        self.assertEqual(finding["test_name"], "GLUCOSE")
        self.assertEqual(finding["status"], "UNKNOWN")
        self.assertNotIn("reference", (finding.get("original_test_name") or "").lower())
        self.assertFalse(
            any("reference" in (f.get("test_name") or "").lower() for f in analyzed)
        )

    def test_interpretation_counts_and_overall_status(self):
        text = "\n".join([
            "Hemoglobin: 9.8 g/dL (12.0 - 15.0 g/dL)",
            "WBC: 13200 /µL (4000 - 11000 /µL)",
            "Creatinine: 0.9 mg/dL (0.5 - 1.2 mg/dL)",
            "Glucose: 142 mg/dL (70 - 99 mg/dL)",
        ])
        analyzed = self._analyze(text)
        result = interpret_findings(analyzed, {"patient_name": "Asha Rao"})

        self.assertEqual(result["overall_status"], "Multiple Abnormal Values")
        self.assertEqual(result["counts"]["total"], 4)
        self.assertEqual(result["counts"]["high"], 2)
        self.assertEqual(result["counts"]["low"], 1)
        self.assertEqual(result["counts"]["normal"], 1)
        self.assertEqual(result["counts"]["abnormal"], 3)
        self.assertEqual(len(result["key_findings"]), 3)
        self.assertEqual(len(result["normal_parameters"]), 1)
        self.assertIn("Multiple Abnormal Values", result["summary"])
        self.assertTrue(result["disclaimer"])
        self.assertIn("not a definitive diagnosis", result["disclaimer"])

    def test_conditional_recommendations_follow_actual_values(self):
        text = "\n".join([
            "Hemoglobin: 9.8 g/dL (12.0 - 15.0 g/dL)",
            "WBC: 13200 /µL (4000 - 11000 /µL)",
            "Glucose: 142 mg/dL (70 - 99 mg/dL)",
            "Total Cholesterol: 240 mg/dL (< 200 mg/dL)",
        ])
        result = interpret_findings(self._analyze(text))
        recommendations = " ".join(result["recommendations"]).lower()

        self.assertIn("anemia", recommendations)
        self.assertIn("iron studies", recommendations)
        self.assertIn("infection", recommendations)
        self.assertIn("confirmatory", recommendations)
        self.assertIn("cardiovascular", recommendations)

    def test_no_abnormal_values_reports_normal(self):
        text = "\n".join([
            "Hemoglobin: 13.5 g/dL (12.0 - 15.0 g/dL)",
            "Creatinine: 0.9 mg/dL (0.5 - 1.2 mg/dL)",
        ])
        result = interpret_findings(self._analyze(text))
        self.assertEqual(result["overall_status"], "Normal")
        self.assertEqual(result["counts"]["abnormal"], 0)
        self.assertEqual(result["key_findings"], [])
        self.assertTrue(result["recommendations"])

    def test_all_unknown_values_are_not_reported_as_normal(self):
        # A parameter without a reference range cannot be called normal.
        result = interpret_findings(self._analyze("Creatinine: 0.9 mg/dL"))
        self.assertEqual(result["overall_status"], "Values Need Verification")
        self.assertNotEqual(result["overall_status"], "Normal")
        self.assertEqual(result["counts"]["normal"], 0)
        self.assertEqual(result["counts"]["unknown"], 1)
        self.assertNotIn("Normal", result["summary"].split(".")[0])
        paragraphs = " ".join(result["final_interpretation"]["paragraphs"]).lower()
        self.assertIn("could not be evaluated", paragraphs)

    def test_interpretation_never_states_a_definite_diagnosis(self):
        text = "Hemoglobin: 9.8 g/dL (12.0 - 15.0 g/dL)"
        result = interpret_findings(self._analyze(text))
        combined = " ".join(
            [result["summary"], result["final_interpretation"]["headline"]]
            + result["final_interpretation"]["paragraphs"]
            + result["recommendations"]
        ).lower()
        self.assertNotIn("you have anemia", combined)
        self.assertNotIn("diagnosed with", combined)
        self.assertIn("possib", combined)


if __name__ == '__main__':
    unittest.main()
