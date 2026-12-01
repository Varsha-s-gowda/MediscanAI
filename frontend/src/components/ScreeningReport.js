import React from "react";
import {
  Activity,
  AlertTriangle,
  Brain,
  CheckCircle2,
  Eye,
  FileText,
  Info,
  Layers,
  Microscope,
  ScanLine,
  ShieldCheck,
  Stethoscope
} from "lucide-react";

/**
 * MediScan AI — AI diagnostic screening report.
 *
 * Every value rendered here is derived from the existing backend response
 * (prediction, confidence, Grad-CAM metadata, model output distribution) or
 * from a static, general description of a model class. Nothing is invented per
 * image: if the backend does not provide a value, the section says so instead of
 * showing placeholder data.
 */

export const AI_DISCLAIMER =
  "This report is generated using an artificial intelligence model and is intended for preliminary medical screening and informational purposes only. It does not constitute a medical diagnosis and should not replace professional medical evaluation.";

const MODULE_PROFILES = {
  chest: {
    key: "chest",
    modelName: "DenseNet-121",
    scanCategory: "Chest X-ray",
    anatomy: "Lung fields (pulmonary parenchyma)",
    specialist: "pulmonologist or general physician",
    imaging: true
  },
  mri: {
    key: "mri",
    modelName: "ResNet-18",
    scanCategory: "Brain MRI",
    anatomy: "Brain parenchyma",
    specialist: "neurologist or neuro-radiologist",
    imaging: true
  },
  ct: {
    key: "ct",
    modelName: "MobileNetV2",
    scanCategory: "Kidney CT",
    anatomy: "Kidney and renal collecting system",
    specialist: "urologist",
    imaging: true
  },
  dental: {
    key: "dental",
    modelName: "EfficientNet-B0",
    scanCategory: "Dental X-ray",
    anatomy: "Dentition (enamel and coronal tooth structure)",
    specialist: "dentist",
    imaging: true
  },
  report: {
    key: "report",
    modelName: "Document OCR + NLP engine",
    scanCategory: "Laboratory report",
    anatomy: "Not applicable to laboratory documents",
    specialist: "primary care physician",
    imaging: false
  }
};

const NORMAL_PATTERNS = [
  /normal/,
  /healthy/,
  /no stone/,
  /no tumor/,
  /no tumour/,
  /notumor/,
  /no cavity/,
  /no caries/,
  /negative/,
  /no significant/,
  /within normal/
];

const REGION_MAP = {
  chest: [
    ["normal", "No abnormal region indicated by the model"],
    ["cardiomegaly", "Cardiac silhouette"],
    ["atelectasis", "Lung bases / dependent lung zones"],
    ["consolidation", "Lung parenchyma (lobar region)"],
    ["edema", "Perihilar lung fields"],
    ["effusion", "Pleural space (costophrenic angles)"],
    ["emphysema", "Upper lung fields"],
    ["fibrosis", "Lung interstitium"],
    ["hernia", "Diaphragmatic region"],
    ["infiltration", "Lung parenchyma"],
    ["thickening", "Pleural margins"],
    ["mass", "Pulmonary / mediastinal region"],
    ["nodule", "Lung parenchyma"],
    ["pneumonia", "Lung parenchyma (lobar region)"],
    ["pneumothorax", "Pleural space"],
    ["covid", "Bilateral lung fields"],
    ["tuberculosis", "Upper lung zones"],
    ["tuberclosis", "Upper lung zones"],
    ["opacity", "Lung parenchyma"]
  ],
  mri: [
    ["notumor", "No abnormal region indicated by the model"],
    ["no tumor", "No abnormal region indicated by the model"],
    ["glioma", "Brain parenchyma (intra-axial)"],
    ["meningioma", "Meninges / extra-axial compartment"],
    ["pituitary", "Pituitary / sellar region"]
  ],
  ct: [
    ["normal", "No abnormal region indicated by the model"],
    ["no stone", "No abnormal region indicated by the model"],
    ["stone", "Renal collecting system"]
  ],
  dental: [
    ["normal", "No abnormal region indicated by the model"],
    ["healthy", "No abnormal region indicated by the model"],
    ["cavity", "Coronal tooth structure (enamel-dentin junction)"],
    ["caries", "Coronal tooth structure (enamel-dentin junction)"]
  ]
};

// General, textbook-level meaning of each model class. These describe the
// condition itself; they are never presented as observations from the image.
const CONDITION_OVERVIEW = {
  chest: {
    normal:
      "No abnormal pattern was detected by the model. A normal screening result means the network did not find a radiographic pattern it associates with the disease classes it was trained on.",
    pneumonia:
      "Pneumonia is an infection of the lung tissue that can cause the air spaces to fill with fluid or inflammatory material.",
    tuberculosis:
      "Tuberculosis is an infectious disease caused by bacteria that most often affects the lungs and can produce areas of lung inflammation or cavitation.",
    covid:
      "COVID-19 is a viral respiratory infection that can produce areas of lung inflammation visible on a chest radiograph.",
    atelectasis:
      "Atelectasis is a partial or complete collapse of a lung or lobe, which reduces the volume of air in that region.",
    cardiomegaly:
      "Cardiomegaly means an enlarged heart shadow on the radiograph, which may relate to an underlying cardiovascular condition.",
    consolidation:
      "Consolidation describes air spaces in the lung that have filled with fluid, pus or cells instead of air.",
    edema:
      "Pulmonary edema is the accumulation of fluid in the lung tissue.",
    effusion:
      "A pleural effusion is a build-up of fluid in the space around the lungs.",
    emphysema:
      "Emphysema is a chronic lung condition in which the small air sacs are damaged, reducing oxygen exchange.",
    fibrosis:
      "Fibrosis is scarring and thickening of lung tissue.",
    hernia:
      "A diaphragmatic hernia is the protrusion of abdominal contents through the diaphragm into the chest.",
    infiltration:
      "Infiltration describes an abnormal accumulation of material such as fluid or cells within the lung tissue.",
    mass:
      "A lung mass is a localised lesion that requires further diagnostic investigation.",
    nodule:
      "A lung nodule is a small, rounded growth in the lung that is usually monitored with follow-up imaging.",
    thickening:
      "Pleural thickening is scarring or thickening of the membrane that lines the lungs.",
    pneumothorax:
      "A pneumothorax is air trapped in the space between the lung and the chest wall, which can partially collapse the lung.",
    opacity:
      "Lung opacity describes an area of increased density on the radiograph that is less clearly defined than the surrounding lung.",
    default:
      "This class describes an imaging pattern the model was trained to recognise. It is not a confirmed clinical diagnosis."
  },
  mri: {
    glioma:
      "A glioma is a tumour that arises from the glial cells that support the nerve cells of the brain.",
    meningioma:
      "A meningioma is a tumour that arises from the membranes that cover the brain and spinal cord.",
    pituitary:
      "A pituitary tumour is an abnormal growth in the pituitary gland, a small gland at the base of the brain.",
    notumor:
      "No tumour pattern was detected by the model in this MRI slice. A normal result means the network did not output any of the tumour classes it was trained on.",
    default:
      "This class describes a brain tumour category the model was trained to recognise. It is not a confirmed clinical diagnosis."
  },
  ct: {
    stone:
      "A kidney stone (nephrolithiasis) is a hard mineral deposit that forms in the kidney and can cause pain or obstruct the flow of urine.",
    normal:
      "No stone pattern was detected by the model in this CT slice. A normal result means the network did not output the stone class for this image.",
    default:
      "This class describes a renal pattern the model was trained to recognise. It is not a confirmed clinical diagnosis."
  },
  dental: {
    cavity:
      "Dental caries, commonly called a cavity, is a permanently damaged area in the hard surface of a tooth caused by acids produced by oral bacteria.",
    caries:
      "Dental caries, commonly called a cavity, is a permanently damaged area in the hard surface of a tooth caused by acids produced by oral bacteria.",
    normal:
      "No caries pattern was detected by the model. A normal result means the network did not find the radiographic appearance it associates with dental caries.",
    healthy:
      "No caries pattern was detected by the model. A healthy result means the network did not find the radiographic appearance it associates with dental caries.",
    default:
      "This class describes a dental pattern the model was trained to recognise. It is not a confirmed clinical diagnosis."
  }
};

export const normalizeText = (value) => String(value ?? "").trim();

const lower = (value) => normalizeText(value).toLowerCase();

const toNumber = (value) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

export function resolveModule(modality, result) {
  const raw = lower(
    `${modality || ""} ${result?.modality || ""} ${result?.fileType || ""} ${result?.analysisType || ""}`
  );
  if (/dental|cavit|tooth|teeth/.test(raw)) return { ...MODULE_PROFILES.dental };
  if (/\bmri\b|brain|neuro/.test(raw)) return { ...MODULE_PROFILES.mri };
  if (/\bct\b|kidney|renal|stone/.test(raw)) return { ...MODULE_PROFILES.ct };
  if (/report|laborator|\blab\b|ocr|blood/.test(raw)) return { ...MODULE_PROFILES.report };
  return { ...MODULE_PROFILES.chest };
}

export function resolveModelName(profile, result) {
  const explicit =
    result?.model_name ||
    result?.modelName ||
    result?.ai_model ||
    result?.architecture ||
    result?.model;
  return normalizeText(explicit) || profile.modelName;
}

export function getScreeningStatus(prediction) {
  const p = lower(prediction);
  if (!p || p.includes("invalid") || p === "unknown" || p === "n/a") {
    return { label: "Unavailable", tone: "muted", isNormal: false, isAbnormal: false };
  }
  if (NORMAL_PATTERNS.some((rx) => rx.test(p))) {
    return { label: "Normal", tone: "normal", isNormal: true, isAbnormal: false };
  }
  return { label: "Abnormal", tone: "abnormal", isNormal: false, isAbnormal: true };
}

export function getAffectedRegion(prediction, moduleKey, status) {
  if (status?.isNormal) return "No abnormal region indicated by the model";
  const entries = REGION_MAP[moduleKey] || [];
  const p = lower(prediction);
  const match = entries.find(([needle]) => p.includes(needle));
  if (match) return match[1];
  if (moduleKey === "report") return "Not applicable to laboratory documents";
  return "Region not localised by the model output";
}

export function getConditionOverview(prediction, moduleKey, result) {
  const p = lower(prediction);

  // Prefer the description the backend already attaches to the model class.
  if (Array.isArray(result?.predictions)) {
    const entry = result.predictions.find(
      (item) => lower(item?.disease || item?.class || item?.label) === p
    );
    if (entry?.description) return normalizeText(entry.description);
  }

  const table = CONDITION_OVERVIEW[moduleKey];
  if (table) {
    if (table[p]) return table[p];
    const key = Object.keys(table).find((k) => k !== "default" && p.includes(k));
    if (key) return table[key];
    if (table.default) return table.default;
  }
  return `The model output the class label "${prediction}". A general description for this class is not stored in the report module.`;
}

export function getTopModelOutputs(result) {
  const outputs = [];

  if (Array.isArray(result?.predictions)) {
    result.predictions.slice(0, 4).forEach((item) => {
      const label = normalizeText(item?.disease || item?.class || item?.label);
      const value = toNumber(item?.confidence ?? item?.probability ?? item?.score);
      if (label && value !== null) outputs.push({ label, value });
    });
  }

  if (outputs.length === 0 && result?.class_probabilities && typeof result.class_probabilities === "object") {
    Object.entries(result.class_probabilities).forEach(([label, value]) => {
      const parsed = toNumber(value);
      if (label && parsed !== null) outputs.push({ label, value: parsed });
    });
  }

  if (outputs.length === 0) {
    const value = toNumber(result?.confidence);
    const label = normalizeText(result?.prediction);
    if (label && value !== null) outputs.push({ label, value });
  }

  return outputs
    .sort((a, b) => b.value - a.value)
    .slice(0, 4)
    .map((item) => ({ ...item, value: Math.round(item.value * 10) / 10 }));
}

function getGradcamState(result) {
  const available =
    Boolean(result?.gradcam_available) ||
    Boolean(result?.gradcam_image) ||
    Boolean(result?.gradcamPath) ||
    Boolean(result?.heatmap) ||
    Boolean(result?.report?.gradcam_image_url);

  const label = normalizeText(result?.gradcam_label);
  const explanation = normalizeText(result?.gradcam_explanation);
  const status = normalizeText(result?.gradcam_status);

  let reason = explanation;
  if (!reason) {
    if (status === "disabled" || result?.gradcam_disabled) {
      reason = "Grad-CAM is disabled in the server configuration for this analysis.";
    } else if (result?.gradcam_error) {
      reason = normalizeText(result.gradcam_error);
    } else if (available) {
      reason = "";
    } else {
      reason = "The backend did not return a Grad-CAM explanation for this analysis.";
    }
  }

  return { available, label, explanation: reason, status };
}

export function buildReportModel({
  result,
  postData,
  modality,
  originalImg,
  gradcamImg,
  gradcamHeatmapImg
}) {
  const profile = resolveModule(modality, result);
  const modelName = resolveModelName(profile, result);
  const isImaging = profile.imaging;

  const rawPrediction = normalizeText(postData?.prediction || result?.prediction);
  const prediction = isImaging
    ? rawPrediction || "Not reported"
    : "Laboratory report (document analysis)";

  const parsedConfidence = toNumber(postData?.confidence ?? result?.confidence);
  const confidencePct =
    isImaging && parsedConfidence !== null
      ? Math.max(0, Math.min(100, Math.round(parsedConfidence * 10) / 10))
      : null;

  const status = isImaging
    ? getScreeningStatus(prediction)
    : { label: "Not applicable", tone: "muted", isNormal: false, isAbnormal: false };

  const region = isImaging
    ? getAffectedRegion(prediction, profile.key, status)
    : "Not applicable to laboratory documents";

  const topOutputs = isImaging ? getTopModelOutputs(result) : [];
  const gradcam = getGradcamState(result);

  const overview = isImaging
    ? getConditionOverview(prediction, profile.key, result)
    : "This module extracts structured measurements from a laboratory document using optical character recognition. It does not run a disease classifier on the document.";

  const abnormalityText = status.isNormal
    ? "No abnormality was detected by the model for this scan."
    : status.isAbnormal
      ? "The model returned a class associated with an abnormal finding."
      : "The model did not return a usable screening result for this scan.";

  const detectedPattern = isImaging
    ? `${modelName} returned "${prediction}" as its highest-probability class for this ${profile.scanCategory.toLowerCase()}.`
    : `Optical character recognition processed the uploaded document and extracted ${Array.isArray(result?.reportFindings) ? result.reportFindings.length : 0} measurement row(s).`;

  const explanation = isImaging
    ? `The model selects one class from the categories it was trained on. The confidence value describes how strongly the network favoured this class, not how severe the condition is or how certain a clinical diagnosis would be.`
    : "Values in the extracted table are transcribed from the uploaded document. The report module does not interpret them as a diagnosis.";

  const predictionIndicates = isImaging
    ? `For this ${profile.scanCategory}, the model ranked "${prediction}" first${
        confidencePct !== null ? ` with ${confidencePct}% confidence` : ""
      }. ${
        status.isNormal
          ? "This suggests the network did not detect a pattern from its trained abnormal classes in this image."
          : status.isAbnormal
            ? "This suggests the network detected an image pattern associated with this class. It is a screening signal that requires professional review."
            : "This result should be reviewed manually because a usable screening output was not produced."
      }`
    : "The document was processed successfully. The extracted measurements should be reviewed against their reference ranges by a clinician.";

  const limitations = [
    "The result is probabilistic and cannot confirm or exclude a medical condition.",
    confidencePct !== null
      ? `A confidence of ${confidencePct}% is a model score for this single prediction, not a measure of disease severity.`
      : "A confidence score was not reported for this analysis.",
    "Image quality, patient positioning, acquisition technique and differences from the training data can change the output.",
    "Conditions outside the model's trained categories may not be recognised at all."
  ];

  const followUp = [
    `Consult a qualified medical professional${isImaging ? ` (for this scan category, a ${profile.specialist} is typically appropriate)` : ""} for interpretation of this result.`,
    "Consider confirmatory investigations as clinically appropriate. The choice of any further test rests with the treating clinician.",
    "Correlate this AI screening result with symptoms, medical history and clinical examination."
  ];

  return {
    profile,
    modelName,
    isImaging,
    prediction,
    confidencePct,
    status,
    region,
    topOutputs,
    overview,
    detectedPattern,
    abnormalityText,
    explanation,
    predictionIndicates,
    limitations,
    followUp,
    gradcam,
    hasGradcam: gradcam.available,
    gradcamImg: gradcamImg || "",
    gradcamHeatmapImg: gradcamHeatmapImg || "",
    originalImg: originalImg || "",
    reportId: postData?.report_id || result?.report_id || "—",
    generatedAt: postData?.generated_at || result?.date || "",
    scanQuality: normalizeText(result?.scan_quality),
    reportFindings: Array.isArray(result?.reportFindings) ? result.reportFindings : [],
    reportSummary: normalizeText(result?.reportSummary)
  };
}

const MODULE_ICON = {
  chest: Stethoscope,
  mri: Brain,
  ct: ScanLine,
  dental: Microscope,
  report: FileText
};

const StatusPill = ({ status }) => (
  <span className={`sr-status-pill ${status.tone}`}>
    <span className="sr-status-dot" />
    {status.label}
  </span>
);

const ConfidenceMeter = ({ value }) => {
  if (value === null) return <span className="sr-muted-value">Not reported</span>;
  return (
    <div className="sr-meter-wrap">
      <span className="sr-meter-value">{value}%</span>
      <span className="sr-meter">
        <span className="sr-meter-fill" style={{ width: `${value}%` }} />
      </span>
    </div>
  );
};

const OutputBars = ({ outputs }) => {
  if (!outputs || outputs.length === 0) return null;
  const max = Math.max(...outputs.map((item) => item.value), 1);
  return (
    <div className="sr-output-bars">
      <div className="sr-subhead">Model output distribution</div>
      {outputs.map((item) => (
        <div className="sr-output-row" key={item.label}>
          <span className="sr-output-label">{item.label}</span>
          <span className="sr-output-track">
            <span
              className="sr-output-fill"
              style={{ width: `${Math.max(4, (item.value / max) * 100)}%` }}
            />
          </span>
          <span className="sr-output-value">{item.value}%</span>
        </div>
      ))}
    </div>
  );
};

const LabTable = ({ rows }) => {
  if (!rows || rows.length === 0) return null;
  return (
    <div className="sr-lab-table-wrap">
      <div className="sr-subhead">Extracted measurements</div>
      <div className="sr-lab-scroll">
        <table className="sr-lab-table">
          <thead>
            <tr>
              <th>Metric</th>
              <th>Value</th>
              <th>Unit</th>
              <th>Reference</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => {
              const st = normalizeText(row?.status || "unknown").toUpperCase();
              const color =
                st === "HIGH" ? "#EF4444" : st === "LOW" ? "#38BDF8" : st === "NORMAL" ? "#34D399" : "#94A3B8";
              return (
                <tr key={`${row?.test_name || "row"}-${index}`}>
                  <td>{row?.test_name || "—"}</td>
                  <td>{row?.value ?? "—"}</td>
                  <td>{row?.unit || "—"}</td>
                  <td>{row?.reference_text || row?.reference || "—"}</td>
                  <td>
                    <span
                      className="sr-lab-badge"
                      style={{ color, borderColor: `${color}55`, background: `${color}18` }}
                    >
                      {st}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};

const GradcamPanel = ({ report }) => {
  const { gradcam, gradcamImg, gradcamHeatmapImg, originalImg } = report;
  // Grad-CAM explains an abnormal prediction. For a normal result there is no
  // abnormal region to highlight, so only the original photograph is shown.
  const normal = Boolean(report.status?.isNormal);

  return (
    <>
      <div className="sr-gradcam-grid">
        <figure
          className="sr-gradcam-tile"
          style={normal ? { gridColumn: "1 / -1" } : undefined}
        >
          <figcaption>Original uploaded image</figcaption>
          {originalImg ? (
            <img src={originalImg} alt="Original uploaded scan" />
          ) : (
            <div className="sr-img-missing">Original image is not available for this record.</div>
          )}
        </figure>
        {!normal && (
          <figure className="sr-gradcam-tile">
            <figcaption>Grad-CAM heatmap</figcaption>
            {gradcamImg ? (
              <img src={gradcamImg} alt="Grad-CAM heatmap" />
            ) : gradcamHeatmapImg ? (
              <img src={gradcamHeatmapImg} alt="Grad-CAM activation map generated by the model" />
            ) : (
              <div className="sr-img-missing">
                Grad-CAM output was not provided by the backend for this analysis.
              </div>
            )}
          </figure>
        )}
      </div>

      {normal ? (
        <div className="sr-notice">
          <Info size={16} />
          <p>
            No Grad-CAM heatmap is generated for a normal result because the model did
            not identify an abnormal region to highlight.
          </p>
        </div>
      ) : report.hasGradcam ? (
        <>
          <div className="sr-callout">
            <Info size={16} />
            <p>
              {gradcam.explanation ||
                `The highlighted regions show where the ${report.modelName} network focused when producing its "${report.prediction}" prediction.`}
            </p>
          </div>
          <div className="sr-legend">
            <span className="sr-legend-bar" />
            <span>
              Cooler colours indicate lower contribution; warmer colours (yellow → red) indicate a stronger
              contribution to the prediction. Highlighted region: <strong>{report.region}</strong>.
            </span>
          </div>
        </>
      ) : (
        <div className="sr-notice">
          <AlertTriangle size={16} />
          <p>{gradcam.explanation || "Grad-CAM is not available for this analysis."}</p>
        </div>
      )}
    </>
  );
};

export function ScreeningReport({ report }) {
  const ModuleIcon = MODULE_ICON[report.profile.key] || Activity;
  const { status } = report;

  return (
    <div className="sr-report">
      {/* Disease Prediction — always the first thing users see */}
      <section
        className={`sr-hero sr-hero-${status.tone}`}
        id="section-disease-prediction"
        aria-label="Disease prediction"
      >
        <div className="sr-hero-top">
          <span className="sr-hero-eyebrow">
            <Activity size={14} />
            Disease Prediction
          </span>
          <StatusPill status={status} />
        </div>

        <h2 className="sr-hero-disease">{report.prediction}</h2>

        <div className="sr-hero-footer">
          <div className="sr-hero-confidence">
            <span className="sr-hero-conf-value">
              {report.confidencePct !== null ? `${report.confidencePct}%` : "Not reported"}
            </span>
            <span className="sr-hero-conf-label">Prediction confidence</span>
          </div>
          <span className="sr-hero-divider" />
          <div className="sr-hero-meta-item">
            <span>AI model</span>
            <strong>{report.modelName}</strong>
          </div>
          <div className="sr-hero-meta-item">
            <span>Scan category</span>
            <strong>
              <ModuleIcon size={14} />
              {report.profile.scanCategory}
            </strong>
          </div>
        </div>

        {report.confidencePct !== null && (
          <span className="sr-hero-meter" aria-hidden="true">
            <span className="sr-hero-meter-fill" style={{ width: `${report.confidencePct}%` }} />
          </span>
        )}
      </section>

      {/* 1. AI Diagnostic Summary */}
      <section className="sr-card" id="section-ai-summary">
        <header className="sr-card-head">
          <span className="sr-icon-badge teal">
            <Activity size={18} />
          </span>
          <div className="sr-card-head-text">
            <h3>1. AI Diagnostic Summary</h3>
            <p>Automated screening output produced by the existing MediScan AI model.</p>
          </div>
        </header>

        <div className="sr-summary-grid">
          <div className="sr-stat sr-stat-wide">
            <span className="sr-stat-label">Predicted condition</span>
            <strong className="sr-stat-value">{report.prediction}</strong>
          </div>
          <div className="sr-stat">
            <span className="sr-stat-label">Model confidence</span>
            <ConfidenceMeter value={report.confidencePct} />
          </div>
          <div className="sr-stat">
            <span className="sr-stat-label">Screening status</span>
            <StatusPill status={status} />
          </div>
          <div className="sr-stat">
            <span className="sr-stat-label">AI model used</span>
            <strong className="sr-stat-value">{report.modelName}</strong>
          </div>
          <div className="sr-stat">
            <span className="sr-stat-label">Scan category</span>
            <span className="sr-stat-value sr-stat-inline">
              <ModuleIcon size={15} />
              {report.profile.scanCategory}
            </span>
          </div>
        </div>
      </section>

      {/* 2. Image Findings */}
      <section className="sr-card" id="section-image-findings">
        <header className="sr-card-head">
          <span className="sr-icon-badge blue">
            <Eye size={18} />
          </span>
          <div className="sr-card-head-text">
            <h3>2. {report.isImaging ? "Image Findings" : "Document Findings"}</h3>
            <p>Reported directly from the model output — no findings are added by the report layer.</p>
          </div>
        </header>

        <div className="sr-findings">
          <div className="sr-finding-row">
            <span className="sr-finding-key">Detected visual pattern</span>
            <span className="sr-finding-val">{report.detectedPattern}</span>
          </div>

          <div className="sr-finding-row">
            <span className="sr-finding-key">
              {report.isImaging ? "Potentially affected region" : "Document scope"}
            </span>
            <span className="sr-finding-val">{report.region}</span>
          </div>

          <div className="sr-finding-row">
            <span className="sr-finding-key">Abnormality status</span>
            <span className="sr-finding-val">
              <span className={`sr-inline-status ${status.tone}`}>{status.label}</span>
              <span className="sr-finding-note">{report.abnormalityText}</span>
            </span>
          </div>

          <div className="sr-finding-row">
            <span className="sr-finding-key">Explanation of the prediction</span>
            <span className="sr-finding-val">{report.explanation}</span>
          </div>
        </div>

        {report.isImaging ? (
          <OutputBars outputs={report.topOutputs} />
        ) : (
          <>
            <LabTable rows={report.reportFindings} />
            {report.reportSummary && <p className="sr-doc-summary">{report.reportSummary}</p>}
          </>
        )}
      </section>

      {/* 3. Grad-CAM Explainability */}
      <section className="sr-card" id="section-gradcam">
        <header className="sr-card-head">
          <span className="sr-icon-badge violet">
            <Layers size={18} />
          </span>
          <div className="sr-card-head-text">
            <h3>3. Grad-CAM Explainability</h3>
            <p>Visual evidence produced by the trained model for this specific image.</p>
          </div>
        </header>

        {report.isImaging ? (
          <GradcamPanel report={report} />
        ) : (
          <div className="sr-notice">
            <Info size={16} />
            <p>Grad-CAM is not applicable to laboratory documents because this module does not run an imaging classifier.</p>
          </div>
        )}
      </section>

      {/* 4. Diagnostic Interpretation */}
      <section className="sr-card" id="section-interpretation">
        <header className="sr-card-head">
          <span className="sr-icon-badge teal">
            <Info size={18} />
          </span>
          <div className="sr-card-head-text">
            <h3>4. Diagnostic Interpretation</h3>
            <p>A plain-language reading of the model output.</p>
          </div>
        </header>

        <div className="sr-interp-grid">
          <div className="sr-interp-block">
            <span className="sr-interp-label">What this condition generally means</span>
            <p>{report.overview}</p>
          </div>
          <div className="sr-interp-block">
            <span className="sr-interp-label">What the model's prediction indicates</span>
            <p>{report.predictionIndicates}</p>
          </div>
          <div className="sr-interp-block">
            <span className="sr-interp-label">Limitations and uncertainty</span>
            <ul className="sr-bullet-list">
              {report.limitations.map((item) => (
                <li key={item}>
                  <span className="sr-bullet" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* 5. Clinical Follow-up */}
      <section className="sr-card" id="section-followup">
        <header className="sr-card-head">
          <span className="sr-icon-badge green">
            <ShieldCheck size={18} />
          </span>
          <div className="sr-card-head-text">
            <h3>5. Clinical Follow-up</h3>
            <p>General, non-prescriptive guidance for the next clinical step.</p>
          </div>
        </header>

        <ul className="sr-followup-list">
          {report.followUp.map((item) => (
            <li key={item}>
              <CheckCircle2 size={16} />
              <span>{item}</span>
            </li>
          ))}
        </ul>
        <p className="sr-followup-note">
          This report does not prescribe medicines, dosages or treatment protocols, and it does not make a
          definitive diagnosis.
        </p>
      </section>

      {/* 6. AI Disclaimer */}
      <section className="sr-card sr-disclaimer-card" id="section-disclaimer">
        <header className="sr-card-head">
          <span className="sr-icon-badge amber">
            <AlertTriangle size={18} />
          </span>
          <div className="sr-card-head-text">
            <h3>6. AI Disclaimer</h3>
          </div>
        </header>
        <p className="sr-disclaimer-text">{AI_DISCLAIMER}</p>
      </section>
    </div>
  );
}

const PrintRow = ({ label, children }) => (
  <div className="rep-sr-row">
    <span className="rep-sr-key">{label}</span>
    <span className="rep-sr-val">{children}</span>
  </div>
);

export function ScreeningReportPrint({ report, patientData }) {
  const { status } = report;

  return (
    <>
      <div className="rep-sheet-header">
        <div className="rep-brand-col">
          <h2>MEDISCAN AI — AI DIAGNOSTIC SCREENING REPORT</h2>
          <p>Preliminary AI screening • Decision-support only</p>
        </div>
        <div className="rep-meta-col">
          <div><strong>Report ID:</strong> {report.reportId}</div>
          <div><strong>Generated:</strong> {report.generatedAt || "—"}</div>
          <div><strong>Category:</strong> {report.profile.scanCategory}</div>
        </div>
      </div>

      <div className="rep-patient-strip">
        <div><strong>Patient:</strong> {patientData?.name || "Anonymous Patient"}</div>
        <div><strong>Patient ID:</strong> {patientData?.patientId || "—"}</div>
        <div><strong>Scan Type:</strong> {report.profile.scanCategory}</div>
        <div><strong>Status:</strong> {status.label}</div>
      </div>

      <div className="rep-sr-hero">
        <div className="rep-sr-hero-eyebrow">DISEASE PREDICTION</div>
        <div className="rep-sr-hero-body">
          <div className="rep-sr-hero-disease">{report.prediction}</div>
          <div className="rep-sr-hero-confidence">
            {report.confidencePct !== null ? `${report.confidencePct}%` : "Not reported"}
            <span>confidence</span>
          </div>
        </div>
        <div className="rep-sr-hero-status">
          Screening status: <strong>{status.label}</strong>
        </div>
      </div>

      <div className="rep-section">
        <h4>1. AI DIAGNOSTIC SUMMARY</h4>
        <div className="rep-sr-kv">
          <PrintRow label="Predicted condition">{report.prediction}</PrintRow>
          <PrintRow label="Model confidence">
            {report.confidencePct !== null ? `${report.confidencePct}%` : "Not reported"}
          </PrintRow>
          <PrintRow label="Screening status">{status.label}</PrintRow>
          <PrintRow label="AI model used">{report.modelName}</PrintRow>
          <PrintRow label="Scan category">{report.profile.scanCategory}</PrintRow>
        </div>
      </div>

      <div className="rep-section">
        <h4>2. {report.isImaging ? "IMAGE FINDINGS" : "DOCUMENT FINDINGS"}</h4>
        <div className="rep-sr-kv">
          <PrintRow label="Detected pattern">{report.detectedPattern}</PrintRow>
          <PrintRow label={report.isImaging ? "Potentially affected region" : "Document scope"}>
            {report.region}
          </PrintRow>
          <PrintRow label="Abnormality status">
            {status.label} — {report.abnormalityText}
          </PrintRow>
          <PrintRow label="Explanation">{report.explanation}</PrintRow>
        </div>

        {report.isImaging && report.topOutputs.length > 0 && (
          <div className="rep-sr-outputs">
            <div className="rep-sr-subhead">MODEL OUTPUT DISTRIBUTION</div>
            {report.topOutputs.map((item) => (
              <div className="rep-sr-output-row" key={item.label}>
                <span>{item.label}</span>
                <span className="rep-sr-output-track">
                  <span
                    className="rep-sr-output-fill"
                    style={{ width: `${Math.max(2, Math.min(100, item.value))}%` }}
                  />
                </span>
                <span className="rep-sr-output-value">{item.value}%</span>
              </div>
            ))}
          </div>
        )}

        {!report.isImaging && report.reportFindings.length > 0 && (
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "10px", marginTop: "8px" }}>
            <thead>
              <tr style={{ background: "#F1F5F9", color: "#475569" }}>
                <th style={{ padding: "4px", textAlign: "left" }}>Metric</th>
                <th style={{ padding: "4px", textAlign: "left" }}>Value</th>
                <th style={{ padding: "4px", textAlign: "left" }}>Unit</th>
                <th style={{ padding: "4px", textAlign: "left" }}>Reference</th>
                <th style={{ padding: "4px", textAlign: "left" }}>Status</th>
              </tr>
            </thead>
            <tbody>
              {report.reportFindings.map((row, index) => (
                <tr key={`${row?.test_name || "row"}-${index}`} style={{ borderTop: "1px solid #E2E8F0" }}>
                  <td style={{ padding: "4px", fontWeight: 600 }}>{row?.test_name || "—"}</td>
                  <td style={{ padding: "4px" }}>{row?.value ?? "—"}</td>
                  <td style={{ padding: "4px" }}>{row?.unit || "—"}</td>
                  <td style={{ padding: "4px" }}>{row?.reference_text || row?.reference || "—"}</td>
                  <td style={{ padding: "4px", fontWeight: 700 }}>{normalizeText(row?.status || "—").toUpperCase()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="rep-section">
        <h4>3. GRAD-CAM EXPLAINABILITY</h4>
        {report.isImaging ? (
          <>
            <div className="rep-sr-images">
              <figure style={report.status?.isNormal ? { gridColumn: "1 / -1" } : undefined}>
                <figcaption>Original uploaded image</figcaption>
                {report.originalImg ? (
                  <img src={report.originalImg} alt="Original uploaded scan" />
                ) : (
                  <div className="rep-sr-img-missing">Original image not available.</div>
                )}
              </figure>
              {!report.status?.isNormal && (
                <figure>
                  <figcaption>Grad-CAM heatmap</figcaption>
                  {report.gradcamImg || report.gradcamHeatmapImg ? (
                    <img
                      src={report.gradcamImg || report.gradcamHeatmapImg}
                      alt="Grad-CAM heatmap"
                    />
                  ) : (
                    <div className="rep-sr-img-missing">Grad-CAM not provided by the backend.</div>
                  )}
                </figure>
              )}
            </div>
            <p className="rep-subtext" style={{ marginTop: "6px" }}>
              {report.status?.isNormal
                ? "No Grad-CAM heatmap is generated for a normal result because the model did not identify an abnormal region to highlight."
                : report.gradcam.explanation ||
                  `Regions that most influenced the "${report.prediction}" prediction are highlighted. Warmer colours indicate a stronger contribution.`}
            </p>
          </>
        ) : (
          <p className="rep-subtext">Grad-CAM is not applicable to laboratory documents.</p>
        )}
      </div>

      <div className="rep-section">
        <h4>4. DIAGNOSTIC INTERPRETATION</h4>
        <p className="rep-subtext"><strong>What this condition generally means:</strong> {report.overview}</p>
        <p className="rep-subtext" style={{ marginTop: "4px" }}>
          <strong>What the model's prediction indicates:</strong> {report.predictionIndicates}
        </p>
        <div className="rep-sr-subhead" style={{ marginTop: "6px" }}>LIMITATIONS AND UNCERTAINTY</div>
        <ul className="rep-recs-list" style={{ marginTop: "2px" }}>
          {report.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>

      <div className="rep-section">
        <h4>5. CLINICAL FOLLOW-UP</h4>
        <ol className="rep-recs-list">
          {report.followUp.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ol>
        <p className="rep-subtext" style={{ marginTop: "4px" }}>
          This report does not prescribe medicines, dosages or treatment protocols, and it does not make a
          definitive diagnosis.
        </p>
      </div>

      <div className="rep-section">
        <h4>6. AI DISCLAIMER</h4>
        <div className="rep-disclaimer-box" style={{ marginTop: 0 }}>{AI_DISCLAIMER}</div>
      </div>

      <div className="rep-verified-seal-row">
        <div className="rep-audit-seal">
          <span className="seal-check">✓</span>
          <div>
            <strong>MEDISCAN AI SCREENING ENGINE</strong>
            <div className="seal-sub">Automated preliminary screening • Not a medical diagnosis</div>
          </div>
        </div>
      </div>
    </>
  );
}
