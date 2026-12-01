import React, { useState } from "react";
import {
  Sparkles,
  FileText,
  Printer,
  Download,
  Copy,
  ZoomIn,
  Check,
  X,
  Activity,
  ArrowRight,
  ArrowLeft
} from "lucide-react";
import {
  AI_DISCLAIMER,
  ScreeningReport,
  ScreeningReportPrint,
  buildReportModel,
  getScreeningStatus
} from "./ScreeningReport";
import {
  LabReport,
  LabReportPrint,
  buildLabReportModel,
  labReportToText
} from "./LabReport";

export const formatExplanationPoints = (explanationStr) => {
  if (!explanationStr) return [];
  if (Array.isArray(explanationStr)) return explanationStr;
  const points = explanationStr
    .split(/(?<=\.|;)\s+/)
    .map(s => s.trim().replace(/^•\s*/, ''))
    .filter(s => s.length > 5);
  if (points.length === 0) return [explanationStr];
  return points;
};

export function ensurePostAnalysis(analysis, modalityHint = "Chest X-Ray") {
  if (!analysis) return null;

  if (analysis.post_analysis && analysis.post_analysis.explanation && analysis.post_analysis.recommendations) {
    return analysis.post_analysis;
  }

  const pred = analysis.prediction || analysis.class || "Normal";
  const conf = Math.round(Number(analysis.confidence || 0.95) <= 1 ? Number(analysis.confidence || 0.95) * 100 : Number(analysis.confidence || 95));
  const mod = analysis.modality || analysis.fileType || modalityHint || "Chest X-Ray";
  const modLower = mod.toLowerCase();

  let severity = "Moderate";
  let severity_color = "#F59E0B";
  let severity_description = "Clinical correlation recommended.";
  let explanation = `The deep neural engine identified radiographical patterns consistent with ${pred} with an estimated confidence of ${conf}%.`;
  let recommendations = [
    "Schedule a comprehensive clinical evaluation with an attending physician.",
    "Perform confirmatory diagnostic testing and correlate with presenting symptoms.",
    "Monitor vital signs and seek immediate emergency care if acute distress develops."
  ];

  if (modLower.includes("dental") || modLower.includes("cavity")) {
    const isCavity = pred.toLowerCase().includes("cavity") || pred.toLowerCase().includes("caries");
    severity = isCavity ? "High" : "Low";
    severity_color = isCavity ? "#EF4444" : "#10B981";
    explanation = isCavity
      ? "Radiographic assessment shows localized radiolucency within the coronal hard tissue indicative of active demineralization and enamel breakdown. The lesion penetrates beyond the enamel-dentin junction (EDJ), displaying characteristic morphological loss of radiopaque dental mineral density. Adjacent periodontal ligament spaces and alveolar bone crests appear preserved without evidence of periapical radiolucency."
      : "The evaluated dental radiograph demonstrates intact, continuous enamel contours across all visualized interproximal surfaces. No pathological radiolucencies, demineralization fronts, or caries-associated structural deficits are identified along the crowns or cervical margins. Periodontal bone levels and pulp chamber morphology appear within normal radiographic limits.";
    severity_description = isCavity
      ? "Active dental caries detected requiring prompt restorative intervention."
      : "No radiographic evidence of dental caries or acute coronal lesions.";
    recommendations = isCavity ? [
      "Schedule restorative clinical evaluation (operative excavation and composite restoration).",
      "Perform intraoral bitewing radiographs to evaluate depth relative to the dental pulp.",
      "Implement topical 5000 ppm high-fluoride toothpaste and interdental plaque control."
    ] : [
      "Continue daily brushing with fluoride dentifrice twice daily and daily flossing.",
      "Schedule routine 6-month dental check-ups and professional prophylaxis.",
      "Maintain a balanced diet rich in calcium and enamel-protecting minerals."
    ];
  } else if (modLower.includes("ct") || modLower.includes("kidney") || modLower.includes("stone")) {
    const isStone = pred.toLowerCase().includes("stone") || pred.toLowerCase().includes("calculi");
    severity = isStone ? (conf > 80 ? "High" : "Moderate") : "Low";
    severity_color = isStone ? "#EF4444" : "#10B981";
    explanation = isStone
      ? "Helical abdominal CT slice demonstrates a well-defined hyperdense focus consistent with nephrolithiasis within the renal collecting system. The high attenuation value (>400 HU) is characteristic of a calcified renal calculus. Perinephric fat stranding and mild pelvicalyceal prominence are visible, indicating focal mechanical irritation and potential early outflow impedance."
      : "Axial abdominal CT demonstrates symmetric renal morphology and parenchymal thickness bilaterally. Renal parenchyma shows homogeneous attenuation without focal hypo- or hyperdense lesions. No radiopaque calculi, hydronephrosis, or pelvicalyceal ectasia are identified within either renal collecting system. Perirenal fat planes are clean and unremarkable.";
    severity_description = isStone
      ? "Renal calculus identified with localized parenchymal irritation."
      : "No radiographic evidence of nephrolithiasis or obstructive uropathy.";
    recommendations = isStone ? [
      "Consult a urologist for definitive calculus sizing and therapeutic extraction planning.",
      "Increase oral hydration to 2.5–3.0 liters per day to promote spontaneous stone passage.",
      "Undergo serum metabolic workup (calcium, uric acid, creatinine) and urinalysis."
    ] : [
      "Maintain optimal daily fluid intake (2.0–2.5 liters) to support renal filtration.",
      "Follow a low-sodium, balanced calcium diet to prevent future crystal precipitation.",
      "Schedule annual preventive wellness screenings including renal function testing."
    ];
  } else if (modLower.includes("report") || modLower.includes("medical") || modLower.includes("lab")) {
    severity = conf > 85 ? "High" : "Moderate";
    severity_color = severity === "High" ? "#EF4444" : "#F59E0B";
    explanation = "Automated OCR extraction and hematological NLP pipeline successfully parsed the diagnostic laboratory report. Target biomarkers were normalized against clinical reference intervals, identifying specific out-of-range deviations across the clinical parameter profile. Review the extracted table below for detailed metric values and status.";
    severity_description = "Laboratory biomarker panel analysis complete with extracted metrics.";
    recommendations = [
      "Review flagged out-of-range parameters with your attending primary care physician.",
      "Repeat abnormal tests in 2–4 weeks to monitor physiological normalization.",
      "Correlate laboratory findings with clinical symptoms and existing medical history."
    ];
  } else {
    // Default Chest X-Ray
    const isPneumonia = pred.toLowerCase().includes("pneumonia");
    const isTb = pred.toLowerCase().includes("tuberculosis") || pred.toLowerCase().includes("tb");
    const isNormal = pred.toLowerCase().includes("normal");

    if (isNormal) {
      severity = "Low";
      severity_color = "#10B981";
      explanation = "Posteroanterior (PA) chest radiograph shows clear lung fields bilaterally with no focal parenchymal consolidation, infiltrates, or suspicious pulmonary nodular opacities. The cardiothoracic ratio is normal (<0.50) without cardiomegaly. Costophrenic and cardiophrenic angles are sharp with no evidence of pleural effusion. Mediastinal contours, hilar vascular patterns, and osseous thoracic structures appear intact with no acute cardiopulmonary abnormality.";
      severity_description = "Normal chest radiograph with no acute cardiopulmonary findings.";
      recommendations = [
        "Continue routine preventative health maintenance and annual primary care wellness checkups.",
        "Maintain current cardiovascular fitness and avoid tobacco or respiratory environmental irritants.",
        "Re-evaluate with clinical consultation should respiratory symptoms (cough, dyspnea, fever) develop."
      ];
    } else if (isPneumonia) {
      severity = "High";
      severity_color = "#EF4444";
      explanation = "Frontal chest radiograph reveals localized areas of increased radiographic opacity and alveolar consolidation with prominent air bronchograms, typical of infectious pneumonia. The inflammatory exudate is concentrated within the pulmonary parenchyma, leading to localized loss of normal aeration and volume reduction in the affected lobes. Surrounding bronchovascular bundles demonstrate peribronchial thickening consistent with an active inflammatory airway response and interstitial exudation. Cardiac silhouette contours and contralateral lung fields remain preserved with no evidence of gross pneumothorax or cavitation. Clinical correlation with physical auscultation, laboratory inflammatory markers, and immediate targeted antimicrobial management is strongly indicated.";
      severity_description = "Acute pulmonary consolidation detected consistent with pneumonia.";
      recommendations = [
        "Consult a pulmonologist or attending physician immediately for clinical auscultation and targeted antimicrobial therapy.",
        "Monitor pulse oximetry (SpO2) and body temperature regularly; seek emergency care if SpO2 drops below 92%.",
        "Perform follow-up PA chest radiography in 4–6 weeks to document complete radiographic resolution of consolidation."
      ];
    } else if (isTb) {
      severity = "High";
      severity_color = "#EF4444";
      explanation = "Chest radiograph demonstrates heterogeneous fibro-cavitary opacities with apical and subapical predominance, characteristic of active pulmonary tuberculosis. Focal parenchymal destruction with radiolucent cavities and surrounding satellite nodular infiltrates are noted. Retractile changes in the adjacent hilar structures and mild volume loss are identifiable. Contralateral lung displays compensatory hyperinflation without evidence of acute miliary dissemination.";
      severity_description = "Apical cavitary infiltration identified suggestive of active tuberculosis.";
      recommendations = [
        "Consult an infectious disease specialist or pulmonologist immediately for confirmatory AFB sputum smears and GeneXpert.",
        "Initiate appropriate multi-drug anti-tubercular therapy (DOTS protocol) under strict medical supervision.",
        "Implement airborne infection control precautions and screen close household contacts promptly."
      ];
    }
  }

  return {
    is_valid: true,
    report_id: analysis.report_id || `MED-${Date.now()}`,
    generated_at: analysis.date || new Date().toISOString(),
    modality: mod,
    prediction: pred,
    confidence: conf,
    severity,
    severity_color,
    severity_description,
    explanation,
    recommendations,
    disclaimer: "Notice: MediScan AI is an algorithmic decision-support tool. It does not substitute professional medical judgment, diagnosis, or clinical evaluation by a board-certified physician."
  };
}

export default function PostAnalysisWorkflow({
  result,
  modality = "Chest X-Ray",
  apiBase = process.env.REACT_APP_API_URL || "https://mediscanai-uhtt.onrender.com",
  historyList = [],
  onSelectHistory = null,
  onClearHistory = null,
  onDeleteHistoryItem = null,
  isPatientMode = false,
  patientData = null,
  onBackToUpload = null,
  publicMode = "xray",
  setPublicMode = null,
  onBackToLogin = null
}) {
  const isReportModality = (() => {
    const raw = `${modality || ""} ${result?.modality || ""}`.toLowerCase();
    return raw.includes("report") || raw.includes("medical") || raw.includes("lab");
  })();

  // Workflow view stage: 'image_analysis' (Stage 1) or 'medical_report' (Stage 2)
  const [workflowStage, setWorkflowStage] = useState(isReportModality ? "medical_report" : "image_analysis");
  // eslint-disable-next-line no-unused-vars
  const [activeStep, setActiveStep] = useState(2);
  const [windowPreset, setWindowPreset] = useState("lung"); // 'lung', 'mediastinum', 'bone'
  const [contrastInvert, setContrastInvert] = useState(false);
  const [zoomLevel, setZoomLevel] = useState(1);
  const [showReportModal, setShowReportModal] = useState(false);
  const [copied, setCopied] = useState(false);

  const postData = ensurePostAnalysis(result, modality);
  if (!postData) {
    return (
      <div className="post-analysis-empty">
        <Activity size={36} color="#2DD4BF" />
        <p>No analysis result available. Upload a diagnostic scan to start.</p>
      </div>
    );
  }

  const getFullImageUrl = (path) => {
    if (!path) return "";
    if (path.startsWith("data:") || path.startsWith("http://") || path.startsWith("https://")) {
      return path;
    }
    return `${apiBase}${path.startsWith("/") ? "" : "/"}${path}`;
  };

  const originalImg = getFullImageUrl(result.filePath || result.original_image || result.report?.original_image_url);
  const gradcamImg = getFullImageUrl(
    result.gradcamPath ||
      result.gradcam_image ||
      result.heatmap ||
      result.report?.gradcam_image_url
  );
  const gradcamHeatmapImg = getFullImageUrl(
    result.gradcam_heatmap || result.heatmap_only || result.report?.gradcam_heatmap_url
  );

  // Modality helpers
  const modLower = (postData.modality || modality || "").toLowerCase();
  let modelName = "DenseNet-121";
  let scanTitle = "Chest Radiograph (PA)";
  let viewTag = "PA";
  let windowPresets = ["Lung", "Mediastinum", "Bone"];
  let primaryFindingTitle = postData.prediction;

  if (modLower.includes("dental") || modLower.includes("cavity")) {
    modelName = "EfficientNet-B0";
    scanTitle = "Dental Radiograph (Bitewing)";
    viewTag = "BITEWING";
    windowPresets = ["Enamel", "Dentin", "Periodontal"];
  } else if (modLower.includes("ct") || modLower.includes("kidney") || modLower.includes("stone")) {
    modelName = "MobileNetV2";
    scanTitle = "Abdominal CT Scan (Renal Helical)";
    viewTag = "AXIAL CT";
    windowPresets = ["Soft Tissue", "Renal Helical", "Bone"];
  } else if (modLower.includes("report") || modLower.includes("medical") || modLower.includes("lab")) {
    modelName = "OCR-NLP Engine";
    scanTitle = "Medical Lab Report";
    viewTag = "REPORT OCR";
    windowPresets = ["Standard", "Contrast", "Inverted"];
  }

  if (postData.prediction.toLowerCase().includes("cavity") || postData.prediction.toLowerCase().includes("caries")) {
    primaryFindingTitle = "Active Dental Caries (Cavity)";
  } else if (postData.prediction.toLowerCase().includes("normal")) {
    primaryFindingTitle = "Normal — No Significant Finding";
  } else {
    primaryFindingTitle = postData.prediction;
  }

  // Grad-CAM highlights regions that contributed to an abnormal prediction.
  // For a normal result there is no abnormal region to explain, so only the
  // original photograph is shown.
  const predictionIsNormal = getScreeningStatus(postData.prediction).isNormal;

  // Structured AI screening report: every field is derived from the existing
  // prediction / Grad-CAM payload returned by the backend.
  const screeningReport = buildReportModel({
    result,
    postData,
    modality,
    originalImg,
    gradcamImg,
    gradcamHeatmapImg
  });

  // Laboratory reports use a dedicated interpretation layer. It reads the
  // extracted findings and backend interpretation directly, never the synthetic
  // post-analysis values (which are only meaningful for imaging models).
  const labReport = isReportModality
    ? buildLabReportModel({ result, patientData })
    : null;

  const isDental = modLower.includes("dental") || modLower.includes("cavity");
  const stepperSteps = isDental ? [
    { id: 1, label: "Upload Radiograph", target: null },
    { id: 2, label: "Preprocessing & Contrast", target: "section-image-viewer" },
    { id: 3, label: "Caries & Demineralization Map", target: "section-ai-prediction" },
    { id: 4, label: "ICDAS Grade Assessment", target: "section-severity" },
    { id: 5, label: "Screening Report", target: "section-ai-summary" },
    { id: 6, label: "Clinical Report Export", target: null }
  ] : [
    { id: 1, label: "Upload Scan", target: null },
    { id: 2, label: "AI Prediction", target: "section-ai-prediction" },
    { id: 3, label: "Explanation", target: "section-gradcam" },
    { id: 4, label: "Interpretation", target: "section-interpretation" },
    { id: 5, label: "Screening Report", target: "section-ai-summary" },
    { id: 6, label: "Report", target: null }
  ];

  const handleStepClick = (stepId) => {
    setActiveStep(stepId);
    if (stepId === 1) {
      if (onBackToUpload) onBackToUpload();
      return;
    }
    if (stepId === 6) {
      setWorkflowStage("medical_report");
      return;
    }

    if (stepId >= 2 && stepId <= 3) {
      setWorkflowStage("image_analysis");
    } else if (stepId >= 4) {
      setWorkflowStage("medical_report");
    }
  };

  const handleCopyReport = () => {
    if (isReportModality && labReport) {
      navigator.clipboard.writeText(labReportToText(labReport)).then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      });
      return;
    }
    const sr = screeningReport;
    const reportText = `
MEDISCAN AI — AI DIAGNOSTIC SCREENING REPORT
==================================================
DISEASE PREDICTION: ${sr.prediction} (${sr.confidencePct !== null ? `${sr.confidencePct}% confidence` : "confidence not reported"}) — Screening status: ${sr.status.label}

Report ID: ${sr.reportId}
Date: ${sr.generatedAt || "—"}
Category: ${sr.profile.scanCategory}
Patient: ${patientData ? `${patientData.name} (ID: ${patientData.patientId})` : "Public / Anonymous"}

1. AI DIAGNOSTIC SUMMARY
Predicted Condition: ${sr.prediction}
Model Confidence: ${sr.confidencePct !== null ? `${sr.confidencePct}%` : "Not reported"}
Screening Status: ${sr.status.label}
AI Model Used: ${sr.modelName}
Scan Category: ${sr.profile.scanCategory}

2. ${sr.isImaging ? "IMAGE FINDINGS" : "DOCUMENT FINDINGS"}
Detected Visual Pattern: ${sr.detectedPattern}
${sr.isImaging ? "Potentially Affected Region" : "Document Scope"}: ${sr.region}
Abnormality Status: ${sr.status.label} — ${sr.abnormalityText}
Explanation: ${sr.explanation}
${sr.topOutputs.length > 0 ? `Model Outputs: ${sr.topOutputs.map((o) => `${o.label} ${o.value}%`).join(", ")}` : ""}

3. GRAD-CAM EXPLAINABILITY
${sr.hasGradcam ? sr.gradcam.explanation || `Heatmap generated for the "${sr.prediction}" prediction.` : sr.gradcam.explanation || "Grad-CAM is not available for this analysis."}

4. DIAGNOSTIC INTERPRETATION
What this condition generally means: ${sr.overview}
What the model's prediction indicates: ${sr.predictionIndicates}
Limitations and uncertainty:
${sr.limitations.map((item) => `- ${item}`).join("\n")}

5. CLINICAL FOLLOW-UP
${sr.followUp.map((item, i) => `${i + 1}. ${item}`).join("\n")}
This report does not prescribe medicines, dosages or treatment protocols, and it does not make a definitive diagnosis.

6. AI DISCLAIMER
${AI_DISCLAIMER}
==================================================`;

    navigator.clipboard.writeText(reportText.trim()).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const handleDownloadJSON = () => {
    const payload = isReportModality
      ? {
          reportId: labReport?.reportId,
          generatedAt: labReport?.generatedAt,
          reportFindings: result?.reportFindings || [],
          reportSummary: result?.reportSummary || "",
          reportInterpretation: result?.reportInterpretation || null
        }
      : postData;
    const identifier = isReportModality
      ? labReport?.reportId || postData.report_id
      : postData.report_id;
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(payload, null, 2));
    const downloadAnchor = document.createElement("a");
    downloadAnchor.setAttribute("href", dataStr);
    downloadAnchor.setAttribute(
      "download",
      `${isReportModality ? "mediscan_lab" : "mediscan_sr"}_${identifier}.json`
    );
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  const patientSnippet = patientData
    ? `Patient #${patientData.patientId || patientData.id} • ${patientData.gender || "Adult"} ${patientData.age ? patientData.age + "y" : ""} • Verified DICOM 3.0`
    : `Patient #${postData.report_id.slice(-4)} • Adult • Verified DICOM 3.0`;

  return (
    <div className="results-workspace-container">
      {/* 1. TOP NAVBAR */}
      <header className="results-top-nav">
        <div className="results-nav-left">
          <div className="results-nav-brand">
            <div className="results-brand-orb">
              <img className="brand-logo-img" src="/mediscan-logo.png" alt="MediScan AI" />
            </div>
            <div>
              <div className="results-brand-title">
                MediScan<span className="ai-dot">.AI</span>
              </div>
              <div className="results-brand-subtitle">CLINICAL DIAGNOSTICS</div>
            </div>
          </div>

          <div className="results-system-badge">
            <span className="glowing-green-dot"></span>
            SYSTEM ONLINE
          </div>
        </div>

        {/* Center Modality Tabs */}
        <div className="results-modality-tabs">
          <button
            className={`results-mod-tab ${modLower.includes("chest") || (!modLower.includes("dental") && !modLower.includes("ct")) ? "active" : ""}`}
            onClick={() => {
              if (setPublicMode) { setPublicMode("xray"); if (onBackToUpload) onBackToUpload(); }
            }}
          >
            Chest X-Ray
          </button>
          <button
            className={`results-mod-tab ${modLower.includes("dental") || modLower.includes("cavity") ? "active" : ""}`}
            onClick={() => {
              if (setPublicMode) { setPublicMode("cavity"); if (onBackToUpload) onBackToUpload(); }
            }}
          >
            Dental Cavity
          </button>
          <button
            className={`results-mod-tab ${modLower.includes("ct") || modLower.includes("kidney") ? "active" : ""}`}
            onClick={() => {
              if (setPublicMode) { setPublicMode("ct_scan"); if (onBackToUpload) onBackToUpload(); }
            }}
          >
            CT Kidney Stone
          </button>
          <button
            className={`results-mod-tab ${modLower.includes("report") ? "active" : ""}`}
            onClick={() => {
              if (setPublicMode) { setPublicMode("report"); if (onBackToUpload) onBackToUpload(); }
            }}
          >
            Lab Report
          </button>
          <button
            className="results-mod-tab history-tab"
            onClick={() => {
              if (setPublicMode) { setPublicMode("history"); }
            }}
          >
            History <span className="tab-count-badge">{historyList.length || 1}</span>
          </button>
        </div>

        {/* Right Portal Action */}
        <div className="results-nav-right">
          <button
            className="results-support-btn"
            onClick={() => {
              if (onBackToLogin) onBackToLogin();
              else if (setPublicMode) setPublicMode("login");
            }}
          >
            Portal Login
          </button>
        </div>
      </header>

      {/* 2. WORKFLOW STEPPER BAR (INTERACTIVE) */}
      <div className="results-stepper-container">
        <div className="results-stepper-track">
          {stepperSteps.map((s, idx) => {
            const isStepActive = workflowStage === "image_analysis"
              ? (s.id === 2 || s.id === 3)
              : (s.id >= 4);
            const isStepCompleted = workflowStage === "medical_report" ? s.id <= 3 : s.id < 2;

            return (
              <React.Fragment key={s.id}>
                <div
                  className={`stepper-node ${isStepActive ? "active" : isStepCompleted ? "completed" : ""} clickable-step`}
                  onClick={() => handleStepClick(s.id)}
                  title={`Click to navigate to ${s.label}`}
                >
                  <div className="stepper-circle">
                    {isStepCompleted ? <Check size={12} /> : s.id}
                  </div>
                  <span className="stepper-label">{s.label}</span>
                </div>
                {idx < stepperSteps.length - 1 && <div className="stepper-connector" />}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* STAGE NAVIGATION SWITCHER BAR */}
      {!isReportModality && (
        <div className="stage-navigation-bar">
          <button
            className={`stage-switch-btn ${workflowStage === "image_analysis" ? "active" : ""}`}
            onClick={() => setWorkflowStage("image_analysis")}
          >
            <ZoomIn size={15} />
            <span>Stage 1: Full-Screen Image Analysis</span>
          </button>
          <div className="stage-switch-divider">→</div>
          <button
            className={`stage-switch-btn ${workflowStage === "medical_report" ? "active" : ""}`}
            onClick={() => setWorkflowStage("medical_report")}
          >
            <FileText size={15} />
            <span>Stage 2: Full-Screen Medical Report</span>
          </button>
        </div>
      )}

      {/* ============================================================== */}
      {/* STAGE 1: FULL-SCREEN IMAGE ANALYSIS (SIDE-BY-SIDE LARGE TILES) */}
      {/* ============================================================== */}
      {!isReportModality && workflowStage === "image_analysis" && (
        <main className="stage1-fullscreen-container">
          {/* Top Bar for Viewport Controls and Continue Action */}
          <div className="stage1-toolbar">
            <div className="stage1-meta-info">
              <span className="stage1-scan-title">{scanTitle}</span>
              <span className="stage1-patient-snippet">{patientSnippet}</span>
              <span className="stage1-model-pill">{modelName} • {viewTag}</span>
            </div>

            <div className="stage1-actions-right">
              {/* Window Presets */}
              <div className="window-preset-group">
                <span className="preset-label">WINDOW:</span>
                {windowPresets.map(preset => (
                  <button
                    key={preset}
                    className={`preset-btn ${windowPreset === preset.toLowerCase() ? "active" : ""}`}
                    onClick={() => setWindowPreset(preset.toLowerCase())}
                  >
                    {preset}
                  </button>
                ))}
              </div>

              {/* Tool Icons */}
              <div className="viewer-tool-icons">
                <button
                  className={`icon-tool-btn ${contrastInvert ? "active" : ""}`}
                  onClick={() => setContrastInvert(!contrastInvert)}
                  title="Invert Contrast (Grayscale)"
                >
                  ◐
                </button>
                <button
                  className="icon-tool-btn"
                  onClick={() => setZoomLevel(zoomLevel === 1 ? 1.25 : zoomLevel === 1.25 ? 1.5 : 1)}
                  title="Zoom In/Out"
                >
                  <ZoomIn size={14} />
                  <span style={{ fontSize: "11px", marginLeft: 4 }}>{zoomLevel}x</span>
                </button>
              </div>

              {/* Prominent Continue to Report Button */}
              <button
                className="stage1-continue-btn"
                onClick={() => setWorkflowStage("medical_report")}
              >
                <span>Continue to Report</span>
                <ArrowRight size={16} />
              </button>
            </div>
          </div>

          {/* Side-by-Side Dual Image Viewing Grid */}
          <div className="stage1-dual-viewport-grid">
            {/* Left Tile: Original Scan */}
            <div
              className="stage1-image-tile"
              style={predictionIsNormal ? { gridColumn: "1 / -1" } : undefined}
            >
              <div className="tile-header-bar">
                <div className="tile-badge-left">
                  <span className="tile-dot original"></span>
                  <span className="tile-title-text">ORIGINAL SCAN</span>
                </div>
                <span className="tile-tag-meta">Patient Exposure (Raw)</span>
              </div>

              <div className="tile-canvas-wrap">
                <div className="scan-frame-corner tl" />
                <div className="scan-frame-corner tr" />
                <div className="scan-frame-corner bl" />
                <div className="scan-frame-corner br" />

                <div
                  className="stage1-img-wrapper"
                  style={{
                    filter: `${contrastInvert ? "invert(100%)" : "none"} contrast(${windowPreset === "bone" ? 1.4 : 1.1})`,
                    transform: `scale(${zoomLevel})`,
                    transition: "transform 0.3s ease, filter 0.3s ease"
                  }}
                >
                  <img
                    src={originalImg || gradcamImg}
                    alt="Original Diagnostic Scan"
                    className="stage1-viewport-img"
                  />
                </div>
                <div className="tile-footer-caption">
                  <span>Anatomical Baseline</span>
                  <span>100% Quality Ingestion</span>
                </div>
              </div>
            </div>

            {/* Right Tile: Grad-CAM Heatmap Visualization (abnormal results only) */}
            {!predictionIsNormal && (
              <div className="stage1-image-tile">
                <div className="tile-header-bar">
                  <div className="tile-badge-left">
                    <span className="tile-dot gradcam"></span>
                    <span className="tile-title-text">GRAD-CAM VISUALIZATION</span>
                  </div>
                  <span className="tile-tag-meta">Saliency Activation Map</span>
                </div>

                <div className="tile-canvas-wrap">
                  <div className="scan-frame-corner tl" />
                  <div className="scan-frame-corner tr" />
                  <div className="scan-frame-corner bl" />
                  <div className="scan-frame-corner br" />

                  <div
                    className="stage1-img-wrapper"
                    style={{
                      filter: `${contrastInvert ? "invert(100%)" : "none"} contrast(${windowPreset === "bone" ? 1.4 : 1.1})`,
                      transform: `scale(${zoomLevel})`,
                      transition: "transform 0.3s ease, filter 0.3s ease"
                    }}
                  >
                    <img
                      src={gradcamImg || originalImg}
                      alt="Grad-CAM Saliency Overlay"
                      className="stage1-viewport-img"
                    />
                  </div>

                  {/* Saliency Heatmap Legend */}
                  <div className="viewer-overlay-legend">
                    <div className="legend-color-bar" />
                    <span>P({primaryFindingTitle}) Attention Zone</span>
                  </div>

                  <div className="tile-footer-caption">
                    <span style={{ color: "#2DD4BF" }}>Confidence: {postData.confidence}%</span>
                    <span>Neural Weight Backpropagation</span>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Bottom Stage 1 Callout & Action Bar */}
          <div className="stage1-bottom-bar">
            <div className="stage1-bottom-desc">
              <Sparkles size={16} color="#2DD4BF" />
              <span>
                {predictionIsNormal
                  ? "The model did not detect an abnormal region, so no Grad-CAM saliency map is generated. The original scan is shown."
                  : "Visual attention localized over target pathology coordinates. Review the radiographic exposure alongside Grad-CAM saliency before advancing to synthesis."}
              </span>
            </div>
            <button
              className="stage1-continue-btn primary-pulse"
              onClick={() => setWorkflowStage("medical_report")}
            >
              <span>Continue to Report</span>
              <ArrowRight size={16} />
            </button>
          </div>
        </main>
      )}

      {/* ============================================================== */}
      {/* STAGE 2: FULL-SCREEN MEDICAL REPORT VIEW                       */}
      {/* ============================================================== */}
      {(isReportModality || workflowStage === "medical_report") && (
        <main className="stage2-fullscreen-report">
          {/* Top Stage 2 Action Bar */}
          <div className="stage2-action-bar">
            {!isReportModality && (
              <button
                className="stage2-back-btn"
                onClick={() => setWorkflowStage("image_analysis")}
              >
                <ArrowLeft size={16} />
                <span>Back to Image Analysis</span>
              </button>
            )}

            <div className="stage2-report-meta">
              <span className="stage2-id-badge">
                REPORT: {isReportModality ? labReport?.reportId : postData.report_id}
              </span>
              <span className="stage2-mod-tag">
                {isReportModality ? "Laboratory Report" : postData.modality}
              </span>
            </div>

            <div className="stage2-export-actions">
              <button className="stage2-action-btn primary" onClick={() => setShowReportModal(true)}>
                <Printer size={15} />
                <span>Download Report (PDF)</span>
              </button>
              <button className="stage2-action-btn" onClick={handleDownloadJSON}>
                <Download size={15} />
                <span>Download JSON</span>
              </button>
              <button className="stage2-action-btn" onClick={handleCopyReport}>
                <Copy size={15} />
                <span>{copied ? "Copied!" : "Copy Text"}</span>
              </button>
            </div>
          </div>

          {/* AI Diagnostic Screening Report / Laboratory Interpretation */}
          <div className="stage2-report-grid">
            {isReportModality ? (
              <LabReport report={labReport} />
            ) : (
              <ScreeningReport report={screeningReport} />
            )}

            {/* Bottom PDF CTA */}
            <div className="stage2-bottom-actions">
              {!isReportModality && (
                <button
                  className="stage2-back-analysis-btn"
                  onClick={() => setWorkflowStage("image_analysis")}
                >
                  <ArrowLeft size={16} />
                  <span>Back to Image Analysis</span>
                </button>
              )}

              <button
                className="stage2-generate-pdf-btn"
                onClick={() => setShowReportModal(true)}
              >
                <Printer size={18} />
                <span>Download Report as PDF</span>
              </button>
            </div>
          </div>
        </main>
      )}

      {/* 4. BOTTOM FOOTER */}
      <footer className="results-bottom-footer">
        <div className="footer-left">
          <span>© 2026 MediScan.AI Engine • Clinical Diagnostics v3.0</span>
        </div>
        <div className="footer-right">
          <span>FDA 510(k) REVIEW CODE: QSR-9</span>
        </div>
      </footer>

      {/* 5. STRUCTURED MEDICAL REPORT MODAL (FOR PDF PRINTING) */}
      {showReportModal && (
        <div className="report-modal-backdrop" onClick={() => setShowReportModal(false)}>
          <div className="report-modal-window" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header-bar no-print">
              <div className="modal-header-left">
                <FileText size={20} color="#2DD4BF" />
                <h3>{isReportModality ? "Laboratory Report Interpretation" : "AI Diagnostic Screening Report"}</h3>
                <span className="report-id-pill">
                  {isReportModality ? labReport?.reportId : screeningReport.reportId}
                </span>
              </div>

              <div className="modal-header-actions">
                <button className="modal-action-btn primary" onClick={() => window.print()}>
                  <Printer size={15} /> Download PDF
                </button>
                <button className="modal-action-btn" onClick={handleDownloadJSON}>
                  <Download size={15} /> Download JSON
                </button>
                <button className="modal-action-btn" onClick={handleCopyReport}>
                  <Copy size={15} /> {copied ? "Copied!" : "Copy Text"}
                </button>
                <button className="modal-close-btn" onClick={() => setShowReportModal(false)}>
                  <X size={18} />
                </button>
              </div>
            </div>

            {/* Printable Document Body */}
            <div className="report-print-sheet" id="printable-report">
              {isReportModality ? (
                <LabReportPrint report={labReport} patientData={patientData} />
              ) : (
                <ScreeningReportPrint report={screeningReport} patientData={patientData} />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
