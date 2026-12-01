import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { ScreeningReport, ScreeningReportPrint, buildReportModel, getScreeningStatus, resolveModule } from "./ScreeningReport";
import PostAnalysisWorkflow from "./PostAnalysisWorkflow";

const base = {
  originalImg: "http://x/img.png",
  gradcamImg: "http://x/cam.png",
  gradcamHeatmapImg: ""
};

describe("screening report data model", () => {
  test("chest abnormal with backend predictions", () => {
    const result = {
      prediction: "COVID-19",
      confidence: 41.41,
      predictions: [
        { disease: "COVID-19", confidence: 41.41, description: "COVID-19 is a viral respiratory infection." },
        { disease: "Pneumonia", confidence: 12.2 }
      ],
      gradcam_available: true,
      gradcam_label: "Grad-CAM: regions contributing to 'COVID-19'",
      gradcam_explanation: "The heatmap highlights the regions ...",
      gradcam_status: "generated"
    };
    const postData = { prediction: "COVID-19", confidence: 41.4, severity_description: "Viral pneumonia pattern." };
    const report = buildReportModel({ result, postData, modality: "Chest X-Ray", ...base });

    expect(report.profile.key).toBe("chest");
    expect(report.modelName).toBe("DenseNet-121");
    expect(report.confidencePct).toBe(41.4);
    expect(report.status).toEqual({ label: "Abnormal", tone: "abnormal", isNormal: false, isAbnormal: true });
    expect(report.region).toBe("Bilateral lung fields");
    expect(report.hasGradcam).toBe(true);
    expect(report.overview).toContain("viral respiratory infection");
    expect(report.topOutputs[0]).toEqual({ label: "COVID-19", value: 41.4 });
  });

  test("chest normal", () => {
    const result = { prediction: "Normal", confidence: 92.2, heatmap: "data:image/png;base64,xx" };
    const postData = { prediction: "Normal", confidence: 92.2 };
    const report = buildReportModel({ result, postData, modality: "Chest X-Ray", ...base });
    expect(report.status.label).toBe("Normal");
    expect(report.region).toBe("No abnormal region indicated by the model");
    expect(report.hasGradcam).toBe(true);
  });

  test("ct stone from class probabilities", () => {
    const result = {
      prediction: "Kidney Stone Detected",
      confidence: 88.4,
      class_probabilities: { Normal: 11.6, Stone: 88.4 },
      heatmap: "data:image/png;base64,xx"
    };
    const postData = { prediction: "Kidney Stone Detected", confidence: 88.4 };
    const report = buildReportModel({ result, postData, modality: "Kidney Stone CT", ...base });
    expect(report.profile.key).toBe("ct");
    expect(report.modelName).toBe("MobileNetV2");
    expect(report.region).toBe("Renal collecting system");
    expect(report.topOutputs[0]).toEqual({ label: "Stone", value: 88.4 });
  });

  test("dental normal", () => {
    const result = { prediction: "Normal / Healthy", confidence: 77.7, heatmap: "data:image/png;base64,xx" };
    const postData = { prediction: "Normal / Healthy", confidence: 77.7 };
    const report = buildReportModel({ result, postData, modality: "Dental X-Ray", ...base });
    expect(report.profile.key).toBe("dental");
    expect(report.modelName).toBe("EfficientNet-B0");
    expect(report.status.label).toBe("Normal");
  });

  test("brain mri notumor", () => {
    const result = { prediction: "No Tumor Detected (Normal)", confidence: 99.1, heatmap: "x" };
    const postData = { prediction: "No Tumor Detected (Normal)", confidence: 99.1 };
    const report = buildReportModel({ result, postData, modality: "Brain MRI", ...base });
    expect(report.profile.key).toBe("mri");
    expect(report.modelName).toBe("ResNet-18");
    expect(report.status.label).toBe("Normal");
  });

  test("lab report has no fabricated prediction", () => {
    const result = {
      reportFindings: [{ test_name: "Hb", value: "10", unit: "g/dL", reference_text: "12-16", status: "LOW" }],
      reportSummary: "Mild anaemia."
    };
    const postData = { prediction: "Normal", confidence: 95 };
    const report = buildReportModel({ result, postData, modality: "Medical Report", ...base });
    expect(report.isImaging).toBe(false);
    expect(report.prediction).toBe("Laboratory report (document analysis)");
    expect(report.confidencePct).toBeNull();
    expect(report.status.label).toBe("Not applicable");
    expect(report.reportFindings).toHaveLength(1);
  });

  test("missing gradcam is handled gracefully", () => {
    const result = {
      prediction: "Pneumonia",
      confidence: 60,
      gradcam_available: false,
      gradcam_status: "disabled",
      gradcam_explanation: "Grad-CAM is disabled in the server configuration."
    };
    const postData = { prediction: "Pneumonia", confidence: 60 };
    const report = buildReportModel({
      result,
      postData,
      modality: "Chest X-Ray",
      originalImg: "",
      gradcamImg: "",
      gradcamHeatmapImg: ""
    });
    expect(report.hasGradcam).toBe(false);
    expect(report.gradcam.explanation).toContain("disabled");
    expect(report.region).toBe("Lung parenchyma (lobar region)");
  });

  test("unknown modality falls back to chest and unknown class yields no localisation", () => {
    expect(resolveModule("", {}).key).toBe("chest");
    expect(getScreeningStatus("").label).toBe("Unavailable");
    const report = buildReportModel({
      result: { prediction: "Some Rare Finding", confidence: 55 },
      postData: { prediction: "Some Rare Finding", confidence: 55 },
      modality: "Chest X-Ray",
      ...base
    });
    expect(report.region).toBe("Region not localised by the model output");
    expect(report.overview).toContain("model was trained to recognise");
  });

  test("renders both screen and printable layouts without crashing", () => {
    const result = {
      prediction: "Pneumonia",
      confidence: 97.5,
      predictions: [
        { disease: "Pneumonia", confidence: 97.5, description: "Pneumonia is an infection of the lung tissue." },
        { disease: "COVID-19", confidence: 1.2 }
      ],
      gradcam_available: true,
      gradcam_status: "generated",
      gradcam_label: "Grad-CAM: regions contributing to 'Pneumonia'",
      gradcam_explanation: "Heatmap explanation from backend."
    };
    const postData = {
      prediction: "Pneumonia",
      confidence: 97.5,
      severity_description: "Acute pulmonary consolidation detected.",
      report_id: "MED-ABC123",
      generated_at: "2026-12-01 10:00:00"
    };
    const report = buildReportModel({ result, postData, modality: "Chest X-Ray", ...base });
    const screen = renderToStaticMarkup(<ScreeningReport report={report} />);
    const print = renderToStaticMarkup(
      <ScreeningReportPrint report={report} patientData={{ name: "Test Patient", patientId: "P1" }} />
    );

    [
      "1. AI Diagnostic Summary",
      "2. Image Findings",
      "3. Grad-CAM Explainability",
      "4. Diagnostic Interpretation",
      "5. Clinical Follow-up",
      "6. AI Disclaimer",
      "DenseNet-121",
      "97.5%"
    ].forEach((text) => expect(screen).toContain(text));

    // The disease prediction hero must come before section 1.
    const heroIndex = screen.indexOf("Disease Prediction");
    const summaryIndex = screen.indexOf("1. AI Diagnostic Summary");
    expect(heroIndex).toBeGreaterThanOrEqual(0);
    expect(summaryIndex).toBeGreaterThan(heroIndex);
    expect(screen).toContain("Pneumonia");
    expect(screen).toContain("sr-hero-disease");

    expect(screen).toContain("http://x/cam.png");
    expect(screen).toContain("http://x/img.png");
    expect(print).toContain("AI DIAGNOSTIC SCREENING REPORT");
    expect(print).toContain("DISEASE PREDICTION");
    expect(print).toContain("rep-sr-hero-disease");
    const printHeroIndex = print.indexOf("DISEASE PREDICTION");
    const printSummaryIndex = print.indexOf("1. AI DIAGNOSTIC SUMMARY");
    expect(printSummaryIndex).toBeGreaterThan(printHeroIndex);
    expect(print).toContain("Heatmap explanation from backend.");
    expect(print).toContain("does not constitute a medical diagnosis");
  });

  test("renders report module without fabricating imaging sections", () => {
    const result = { reportFindings: [], reportSummary: "" };
    const postData = { prediction: "Normal", confidence: 95 };
    const report = buildReportModel({
      result,
      postData,
      modality: "Medical Report",
      originalImg: "",
      gradcamImg: "",
      gradcamHeatmapImg: ""
    });
    const screen_ = renderToStaticMarkup(<ScreeningReport report={report} />);
    expect(screen_).toContain("Document Findings");
    expect(screen_).toContain("Not applicable");
    expect(screen_).toContain("Grad-CAM is not applicable to laboratory documents");
    // Hero still leads, with the document-analysis label and no invented confidence.
    expect(screen_.indexOf("Disease Prediction")).toBeLessThan(
      screen_.indexOf("1. AI Diagnostic Summary")
    );
    expect(screen_).toContain("Laboratory report (document analysis)");
    expect(screen_).toContain("Not reported");
  });

  test("workflow shows the six-section screening report", () => {
    const result = {
      prediction: "Pneumonia",
      confidence: 97.55,
      predictions: [
        { disease: "Pneumonia", confidence: 97.55, description: "Pneumonia is an infection of the lung tissue." }
      ],
      severity: "High",
      heatmap: "data:image/png;base64,AAAA",
      original_image: "/static/uploads/x.png",
      gradcam_label: "Grad-CAM: regions contributing to 'Pneumonia'",
      gradcam_explanation: "Heatmap explanation from backend.",
      gradcam_status: "generated",
      gradcam_available: true,
      post_analysis: {
        prediction: "Pneumonia",
        confidence: 97.5,
        severity: "High",
        severity_description: "Acute pulmonary consolidation detected.",
        explanation: "Backend explanation.",
        recommendations: ["Consult a physician."],
        disclaimer: "Backend disclaimer.",
        report_id: "MED-TEST01",
        generated_at: "2026-12-01 10:00:00"
      }
    };

    render(
      <PostAnalysisWorkflow
        result={result}
        modality="Chest X-Ray"
        apiBase="http://test"
      />
    );

    fireEvent.click(screen.getAllByText(/Continue to Report/i)[0]);

    [
      "1. AI Diagnostic Summary",
      "2. Image Findings",
      "3. Grad-CAM Explainability",
      "4. Diagnostic Interpretation",
      "5. Clinical Follow-up",
      "6. AI Disclaimer",
      "DenseNet-121",
      "Chest X-ray"
    ].forEach((text) => expect(screen.getAllByText(text).length).toBeGreaterThan(0));

    expect(screen.queryByText(/Therapeutic Treatment & Cure Measures/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Red Flags & Emergency Escalation/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Clinical Recommendations & Action Plan/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Specialist Doctor Consultation Guidance/i)).not.toBeInTheDocument();

    // Prominent disease prediction hero, shown before section 1.
    const hero = screen.getByText("Disease Prediction");
    const summaryHeading = screen.getByText("1. AI Diagnostic Summary");
    expect(hero).toBeInTheDocument();
    expect(
      hero.compareDocumentPosition(summaryHeading) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy();
    expect(screen.getAllByText("97.6%").length).toBeGreaterThan(0);

    cleanup();
  });

  test("normal imaging result shows only the photo, never a Grad-CAM heatmap", () => {
    const result = { prediction: "Normal", confidence: 92.2, heatmap: "data:image/png;base64,xx" };
    const postData = { prediction: "Normal", confidence: 92.2 };
    const report = buildReportModel({ result, postData, modality: "Chest X-Ray", ...base });

    const screenMarkup = renderToStaticMarkup(<ScreeningReport report={report} />);
    const printMarkup = renderToStaticMarkup(
      <ScreeningReportPrint report={report} patientData={{ name: "Normal Patient", patientId: "P2" }} />
    );

    expect(screenMarkup).not.toContain("http://x/cam.png");
    expect(screenMarkup).toContain("http://x/img.png");
    expect(screenMarkup).toContain("No Grad-CAM heatmap is generated for a normal result");
    expect(printMarkup).not.toContain("http://x/cam.png");
    expect(printMarkup).toContain("http://x/img.png");
  });

  test("workflow hides the Grad-CAM viewer tile for a normal image", () => {
    render(
      <PostAnalysisWorkflow
        result={{ prediction: "Normal", confidence: 92.2, original_image: "/static/uploads/n.png" }}
        modality="Chest X-Ray"
        apiBase="http://test"
      />
    );

    expect(screen.getByText("ORIGINAL SCAN")).toBeInTheDocument();
    expect(screen.queryByText("GRAD-CAM VISUALIZATION")).not.toBeInTheDocument();
    expect(screen.getByText(/no Grad-CAM saliency map is generated/i)).toBeInTheDocument();

    cleanup();
  });
});
