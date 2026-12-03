import React from "react";
import { render, screen } from "@testing-library/react";
import {
  LabReport,
  LabReportPrint,
  buildLabReportModel,
  labReportToText
} from "./LabReport";
import PostAnalysisWorkflow from "./PostAnalysisWorkflow";

const interpretation = {
  overall_status: "Multiple Abnormal Values",
  counts: { total: 3, high: 1, low: 1, normal: 1, unknown: 0, abnormal: 2 },
  summary:
    "Overall status: Multiple Abnormal Values. 3 parameters analysed: 1 high, 1 low, 1 normal.",
  detailed_findings: [
    {
      test_name: "HEMOGLOBIN",
      display_name: "Hemoglobin",
      original_test_name: "Hemoglobin",
      value: 9.8,
      value_text: "9.8 g/dL",
      unit: "g/dL",
      reference_display: "12.0 - 15.0 g/dL",
      status: "LOW",
      needs_verification: false,
      verification_notes: [],
      interpretation: {
        problem: "Hemoglobin is below the reference range printed on this report.",
        indicates: "A low hemoglobin is called anemia. Anemia is a finding, not a diagnosis.",
        possible_reasons: ["Iron deficiency", "Blood loss"],
        next_steps: ["Discuss the result with a doctor."],
        explanation: "Hemoglobin is low compared with the reference range.",
        critical: false
      }
    },
    {
      test_name: "WBC",
      display_name: "White Blood Cell Count",
      original_test_name: "WBC",
      value: 13200,
      value_text: "13200 /µL",
      unit: "/µL",
      reference_display: "4000 - 11000 /µL",
      status: "HIGH",
      needs_verification: false,
      verification_notes: [],
      interpretation: {
        problem: "White Blood Cell Count is above the reference range printed on this report.",
        indicates: "A high white cell count can be associated with infection or inflammation.",
        possible_reasons: ["Bacterial infection", "Inflammation"],
        next_steps: ["Discuss the result with a doctor."],
        explanation: "White Blood Cell Count is high compared with the reference range.",
        critical: false
      }
    },
    {
      test_name: "CREATININE",
      display_name: "Creatinine",
      original_test_name: "Creatinine",
      value: 0.9,
      value_text: "0.9 mg/dL",
      unit: "mg/dL",
      reference_display: "0.5 - 1.2 mg/dL",
      status: "NORMAL",
      needs_verification: false,
      verification_notes: [],
      interpretation: {
        problem: "Creatinine is within the reference range printed on the report.",
        indicates: "",
        possible_reasons: [],
        next_steps: [],
        explanation: "Within the reference range printed on the report.",
        critical: false
      }
    }
  ],
  key_findings: [
    {
      test_name: "HEMOGLOBIN",
      display_name: "Hemoglobin",
      value_text: "9.8 g/dL",
      reference_display: "12.0 - 15.0 g/dL",
      status: "LOW",
      critical: false,
      explanation: "Hemoglobin is low compared with the reference range.",
      indicates: "A low hemoglobin is called anemia.",
      possible_reasons: ["Iron deficiency"],
      next_step: "Discuss the result with a doctor.",
      next_steps: ["Discuss the result with a doctor."]
    },
    {
      test_name: "WBC",
      display_name: "White Blood Cell Count",
      value_text: "13200 /µL",
      reference_display: "4000 - 11000 /µL",
      status: "HIGH",
      critical: false,
      explanation: "White Blood Cell Count is high compared with the reference range.",
      indicates: "Infection and inflammation are possible.",
      possible_reasons: ["Bacterial infection"],
      next_step: "Discuss the result with a doctor.",
      next_steps: ["Discuss the result with a doctor."]
    }
  ],
  normal_parameters: [
    {
      test_name: "CREATININE",
      display_name: "Creatinine",
      value_text: "0.9 mg/dL",
      reference_display: "0.5 - 1.2 mg/dL",
      note: "Within the reference range printed on the report."
    }
  ],
  recommendations: [
    "Because hemoglobin is below the reference range, anemia is one possible concern."
  ],
  verification: {
    total: 3,
    verified_count: 2,
    needs_verification_count: 1,
    items: [
      {
        display_name: "Sugar",
        value_text: "125 mg/dL",
        reference_display: "Not provided in the report",
        status: "UNKNOWN",
        notes: ["Reference range was not found in the report."]
      }
    ]
  },
  final_interpretation: {
    headline: "Asha, this report contains 2 value(s) outside the reference range.",
    paragraphs: ["The main abnormalities are Hemoglobin and WBC."],
    priority_findings: ["Hemoglobin", "White Blood Cell Count"],
    prompt_attention: false,
    discuss_with_doctor: "Discuss these results with a qualified healthcare professional.",
    disclaimer: "Laboratory interpretation is not a definitive diagnosis."
  },
  disclaimer: "Laboratory interpretation is not a definitive diagnosis.",
  metadata: { patient_name: "Asha Rao" }
};

const makeResult = (withInterpretation = true) => ({
  report_id: "LAB-1001",
  modality: "Medical Report",
  reportFindings: interpretation.detailed_findings,
  reportSummary: interpretation.summary,
  reportInterpretation: withInterpretation ? interpretation : null
});

describe("laboratory report model", () => {
  test("builds the model from the backend interpretation", () => {
    const model = buildLabReportModel({ result: makeResult() });
    expect(model.source).toBe("interpretation");
    expect(model.overallStatus).toBe("Multiple Abnormal Values");
    expect(model.counts.total).toBe(3);
    expect(model.rows).toHaveLength(3);
    expect(model.keyFindings).toHaveLength(2);
    expect(model.normalParameters).toHaveLength(1);
    expect(model.verification.needs_verification_count).toBe(1);
    expect(model.recommendations[0]).toMatch(/hemoglobin/i);
  });

  test("falls back to extracted findings for older records", () => {
    const model = buildLabReportModel({ result: makeResult(false) });
    expect(model.source).toBe("findings");
    expect(model.counts.high).toBe(1);
    expect(model.counts.low).toBe(1);
    expect(model.counts.normal).toBe(1);
    expect(model.overallStatus).toBe("Some Abnormal Values");
    expect(model.keyFindings).toHaveLength(2);
    expect(model.rows[0].displayName).toBe("Hemoglobin");
  });

  test("all-unknown findings are not labelled normal", () => {
    const result = {
      report_id: "LAB-2002",
      modality: "Medical Report",
      reportFindings: [
        {
          test_name: "GLUCOSE",
          display_name: "Sugar",
          value: 125,
          unit: "mg/dL",
          status: "UNKNOWN",
          needs_verification: true,
          verification_notes: ["Reference range was not found in the report."]
        }
      ],
      reportSummary: "",
      reportInterpretation: null
    };
    const model = buildLabReportModel({ result });
    expect(model.overallStatus).toBe("Values Need Verification");
    expect(model.overallStatus).not.toBe("Normal");
  });

  test("renders all laboratory sections", () => {
    const model = buildLabReportModel({ result: makeResult() });
    render(<LabReport report={model} />);

    expect(screen.getByText("Blood Report Summary")).toBeInTheDocument();
    expect(screen.getByText("Detailed Blood Test Analysis")).toBeInTheDocument();
    expect(
      screen.getByText("Key Health Findings – Values Requiring Attention")
    ).toBeInTheDocument();
    expect(screen.getByText("Normal Parameters")).toBeInTheDocument();
    expect(screen.getByText("Recommendations & Next Steps")).toBeInTheDocument();
    expect(screen.getByText("Final Clinical Interpretation")).toBeInTheDocument();
    expect(screen.queryByText("OCR Accuracy & Validation")).not.toBeInTheDocument();

    expect(screen.getAllByText(/A\. What is the problem\?/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Possible reasons/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/What should be done\?/).length).toBeGreaterThan(0);
  });

  test("renders a printable layout with the measured values", () => {
    const model = buildLabReportModel({ result: makeResult() });
    render(<LabReportPrint report={model} patientData={{ name: "Asha Rao", patientId: "P1" }} />);

    expect(screen.getByText("MEDISCAN AI — LABORATORY REPORT INTERPRETATION")).toBeInTheDocument();
    expect(screen.getByText("Asha Rao")).toBeInTheDocument();
    expect(screen.getAllByText("Hemoglobin").length).toBeGreaterThan(0);
    expect(screen.getAllByText("9.8 g/dL").length).toBeGreaterThan(0);
    expect(screen.getByText("FINAL CLINICAL INTERPRETATION")).toBeInTheDocument();
  });

  test("produces plain text for the copy action", () => {
    const model = buildLabReportModel({ result: makeResult() });
    const text = labReportToText(model);
    expect(text).toContain("Overall status: Multiple Abnormal Values");
    expect(text).toContain("DETAILED BLOOD TEST ANALYSIS");
    expect(text).toContain("Hemoglobin: 9.8 g/dL");
    expect(text).not.toContain("OCR ACCURACY & VALIDATION");
    expect(text).toContain("DISCLAIMER");
  });

  test("workflow renders the lab interpreter instead of the imaging report", () => {
    render(<PostAnalysisWorkflow result={makeResult()} modality="Medical Report" apiBase="" />);
    expect(screen.getByText("Blood Report Summary")).toBeInTheDocument();
    expect(screen.queryByText("Disease Prediction")).not.toBeInTheDocument();
    expect(screen.queryByText("Grad-CAM Explainability")).not.toBeInTheDocument();
  });
});
