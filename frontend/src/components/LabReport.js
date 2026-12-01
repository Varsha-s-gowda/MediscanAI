import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Info,
  ListChecks,
  Microscope,
  ShieldAlert,
  Stethoscope
} from "lucide-react";

/**
 * MediScan AI — Laboratory (blood) report interpreter.
 *
 * All values rendered here come from the backend laboratory pipeline
 * (`reportInterpretation`, built by `report_analysis/lab_interpreter.py`) or,
 * for older records, from the already-extracted `reportFindings`.
 *
 * The component never invents a measured value, unit or reference range and it
 * never turns a laboratory value into a definite diagnosis. Missing data is
 * shown as "not detected" / "requires verification" instead of being guessed.
 */

export const LAB_DISCLAIMER =
  "This interpretation is generated from the laboratory values and reference ranges extracted from the uploaded report. It is for preliminary information and education only. Laboratory interpretation is not a definitive diagnosis, and it cannot replace review by a qualified healthcare professional. Always confirm values, units and reference ranges with the original laboratory report and discuss the results with your doctor.";

const STATUS_META = {
  HIGH: { label: "HIGH", tone: "high", color: "#EF4444" },
  LOW: { label: "LOW", tone: "low", color: "#EF4444" },
  NORMAL: { label: "NORMAL", tone: "normal", color: "#34D399" },
  UNKNOWN: { label: "UNKNOWN", tone: "unknown", color: "#94A3B8" }
};

const clean = (value) => String(value ?? "").trim();

const statusMeta = (status) => {
  const key = clean(status).toUpperCase();
  return STATUS_META[key] || STATUS_META.UNKNOWN;
};

const formatNumber = (value) => {
  if (value === null || value === undefined || value === "") return "";
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return clean(value);
  if (Number.isInteger(parsed)) return String(parsed);
  return String(parsed).replace(/0+$/, "").replace(/\.$/, "");
};

const buildValueText = (row) => {
  if (clean(row?.value_text)) return clean(row.value_text);
  const raw = clean(row?.value_raw) || formatNumber(row?.value);
  const unit = clean(row?.unit);
  if (!raw) return "Not detected";
  return `${raw}${unit ? ` ${unit}` : ""}`;
};

const buildReferenceText = (row) => {
  if (clean(row?.reference_display)) return clean(row.reference_display);
  if (clean(row?.reference_text)) {
    const unit = clean(row?.reference_unit || row?.unit);
    if (unit && !clean(row.reference_text).toLowerCase().includes(unit.toLowerCase())) {
      return `${clean(row.reference_text)} ${unit}`;
    }
    return clean(row.reference_text);
  }
  const low = row?.reference_low;
  const high = row?.reference_high;
  const type = clean(row?.reference_type) || "range";
  const unit = clean(row?.reference_unit || row?.unit);
  let text = "";
  if (type === "less_than" && high !== null && high !== undefined) text = `< ${formatNumber(high)}`;
  else if (type === "greater_than" && low !== null && low !== undefined) text = `> ${formatNumber(low)}`;
  else if (low !== null && low !== undefined && high !== null && high !== undefined) {
    text = `${formatNumber(low)} - ${formatNumber(high)}`;
  } else if (low !== null && low !== undefined) text = `> ${formatNumber(low)}`;
  else if (high !== null && high !== undefined) text = `< ${formatNumber(high)}`;
  if (!text) return "Not provided in the report";
  return `${text}${unit ? ` ${unit}` : ""}`;
};

const displayName = (row) =>
  clean(row?.display_name) ||
  clean(row?.original_test_name) ||
  clean(row?.test_name) ||
  "Unknown parameter";

const fallbackInterpretation = (row) => {
  const status = clean(row?.status).toUpperCase();
  const name = displayName(row);
  if (status === "NORMAL") {
    return {
      problem: `${name} is within the reference range printed on the report.`,
      indicates: "",
      possible_reasons: [],
      next_steps: [],
      explanation: "Within the reference range printed on the report.",
      critical: false
    };
  }
  if (status === "UNKNOWN") {
    return {
      problem: `A reliable interpretation of ${name} cannot be produced because the value, unit or reference range could not be confirmed.`,
      indicates:
        "The value should not be treated as normal or abnormal until it has been checked against the original laboratory report.",
      possible_reasons: [
        "The reference range was not detected or was unclear in the OCR text",
        "The unit was missing or could not be matched to this test",
        "The test name may have been recognised incorrectly"
      ],
      next_steps: [
        "Check the original laboratory report and confirm the value, unit and range.",
        "Ask the laboratory or a healthcare professional to verify the result."
      ],
      explanation:
        "This value needs manual verification before it can be interpreted.",
      critical: false
    };
  }
  const high = status === "HIGH";
  return {
    problem: `${name} is ${high ? "above" : "below"} the reference range printed on this report.`,
    indicates: `An isolated ${high ? "high" : "low"} value does not confirm a specific disease.`,
    possible_reasons: [
      "Normal laboratory variation or a temporary change",
      "A medical condition or medication that can affect this parameter",
      "Differences between laboratory reference ranges"
    ],
    next_steps: [
      "Discuss the result with a qualified healthcare professional.",
      "Ask whether the test should be repeated or checked with additional tests.",
      "Correlate the value with your symptoms and medical history."
    ],
    explanation: `Outside the reference range printed on the report.`,
    critical: false
  };
};

const normalizeRow = (row, index) => {
  const status = clean(row?.status).toUpperCase() || "UNKNOWN";
  return {
    key: `${clean(row?.test_name) || "row"}-${index}`,
    displayName: displayName(row),
    valueText: buildValueText(row),
    referenceText: buildReferenceText(row),
    status,
    statusMeta: statusMeta(status),
    interpretation: row?.interpretation || fallbackInterpretation({ ...row, status }),
    critical: Boolean(row?.interpretation?.critical),
    needsVerification:
      Boolean(row?.needs_verification) || (row?.verification_notes?.length || 0) > 0,
    verificationNotes: Array.isArray(row?.verification_notes) ? row.verification_notes : []
  };
};

const fallbackOverallStatus = (counts) => {
  if ((Number(counts.total) || 0) === 0) return "No Values Detected";
  const abnormal = (Number(counts.high) || 0) + (Number(counts.low) || 0);
  const normal = Number(counts.normal) || 0;
  if (abnormal === 0 && normal === 0) return "Values Need Verification";
  if (abnormal === 0) return "Normal";
  if (abnormal <= 2) return "Some Abnormal Values";
  return "Multiple Abnormal Values";
};

const buildFallbackModel = (result, rows) => {
  const counts = {
    total: rows.length,
    high: rows.filter((row) => row.status === "HIGH").length,
    low: rows.filter((row) => row.status === "LOW").length,
    normal: rows.filter((row) => row.status === "NORMAL").length,
    unknown: rows.filter((row) => !["HIGH", "LOW", "NORMAL"].includes(row.status)).length
  };
  counts.abnormal = counts.high + counts.low;

  const keyFindings = rows
    .filter((row) => row.status === "HIGH" || row.status === "LOW")
    .map((row) => ({
      displayName: row.displayName,
      valueText: row.valueText,
      referenceText: row.referenceText,
      status: row.status,
      critical: row.critical,
      explanation: row.interpretation.explanation,
      indicates: row.interpretation.indicates,
      possible_reasons: row.interpretation.possible_reasons || [],
      next_step: (row.interpretation.next_steps || [])[0] || "",
      next_steps: row.interpretation.next_steps || [],
      problem: row.interpretation.problem
    }));

  const normalParameters = rows
    .filter((row) => row.status === "NORMAL")
    .map((row) => ({
      displayName: row.displayName,
      valueText: row.valueText,
      referenceText: row.referenceText,
      note: row.interpretation.explanation
    }));

  const verificationItems = rows
    .filter((row) => row.needsVerification)
    .map((row) => ({
      displayName: row.displayName,
      valueText: row.valueText,
      referenceText: row.referenceText,
      status: row.status,
      notes:
        row.verificationNotes.length > 0
          ? row.verificationNotes
          : ["This value could not be fully validated against the reference range."]
    }));

  return {
    available: rows.length > 0,
    source: "findings",
    overallStatus: fallbackOverallStatus(counts),
    counts,
    rows,
    keyFindings,
    normalParameters,
    recommendations: [
      counts.abnormal > 0
        ? "Share this report with a qualified healthcare professional for a full assessment that includes your symptoms, medical history and examination."
        : "No out-of-range values were detected among the parameters that could be evaluated. Continue routine health checks and discuss this report with your doctor at your next visit."
    ],
    verification: {
      total: counts.total,
      verified_count: counts.total - verificationItems.length,
      needs_verification_count: verificationItems.length,
      items: verificationItems
    },
    finalInterpretation: {
      headline:
        counts.abnormal > 0
          ? `This report contains ${counts.abnormal} value(s) outside the reference range.`
          : "No out-of-range values were detected among the evaluated parameters.",
      paragraphs: [
        counts.abnormal > 0
          ? "The extracted values should be reviewed by a qualified healthcare professional in the context of your symptoms and medical history."
          : "Laboratory values must still be interpreted together with symptoms, medical history and examination.",
        "A detailed, parameter-by-parameter interpretation was not stored with this older record. The measured values and reference ranges above are shown exactly as extracted."
      ],
      priority_findings: keyFindings.slice(0, 3).map((item) => item.displayName),
      prompt_attention: keyFindings.some((item) => item.critical),
      discuss_with_doctor:
        "Discuss these results with a qualified healthcare professional, who can correlate them with your symptoms, medicines and medical history.",
      disclaimer: LAB_DISCLAIMER
    },
    summary: clean(result?.reportSummary) || "",
    disclaimer: LAB_DISCLAIMER,
    metadata: {},
    reportId: result?.report_id || result?.analysisId || result?.recordId || "—",
    generatedAt: result?.date || result?.generated_at || ""
  };
};

export function buildLabReportModel({ result } = {}) {
  const interpretation =
    result?.reportInterpretation || result?.report_interpretation || null;

  const detailedSource = Array.isArray(interpretation?.detailed_findings)
    ? interpretation.detailed_findings
    : Array.isArray(result?.reportFindings)
      ? result.reportFindings
      : [];

  const rows = detailedSource.map(normalizeRow);

  if (!interpretation) {
    return buildFallbackModel(result, rows);
  }

  const keyFindings = (interpretation.key_findings || []).map((item) => ({
    displayName:
      clean(item.display_name) ||
      clean(item.original_test_name) ||
      clean(item.test_name) ||
      "Unknown parameter",
    valueText: clean(item.value_text) || buildValueText(item),
    referenceText: clean(item.reference_display) || buildReferenceText(item),
    status: clean(item.status).toUpperCase() || "UNKNOWN",
    critical: Boolean(item.critical),
    explanation: clean(item.explanation),
    indicates: clean(item.indicates),
    possible_reasons: Array.isArray(item.possible_reasons) ? item.possible_reasons : [],
    next_step: clean(item.next_step) || (item.next_steps || [])[0] || "",
    next_steps: Array.isArray(item.next_steps) ? item.next_steps : [],
    problem: clean(item.problem)
  }));

  const normalParameters = (interpretation.normal_parameters || []).map((item) => ({
    displayName:
      clean(item.display_name) ||
      clean(item.original_test_name) ||
      clean(item.test_name) ||
      "Unknown parameter",
    valueText: clean(item.value_text) || buildValueText(item),
    referenceText: clean(item.reference_display) || buildReferenceText(item),
    note: clean(item.note)
  }));

  const verification = interpretation.verification || {};
  const verificationItems = (verification.items || []).map((item) => ({
    displayName:
      clean(item.display_name) ||
      clean(item.original_test_name) ||
      clean(item.test_name) ||
      "Unknown parameter",
    valueText: clean(item.value_text) || buildValueText(item),
    referenceText: clean(item.reference_display) || buildReferenceText(item),
    status: clean(item.status).toUpperCase() || "UNKNOWN",
    notes: Array.isArray(item.notes) ? item.notes : []
  }));

  return {
    available: rows.length > 0,
    source: "interpretation",
    overallStatus: clean(interpretation.overall_status) || fallbackOverallStatus(interpretation.counts || {}),
    counts: {
      total: Number(interpretation.counts?.total) || rows.length,
      high: Number(interpretation.counts?.high) || 0,
      low: Number(interpretation.counts?.low) || 0,
      normal: Number(interpretation.counts?.normal) || 0,
      unknown: Number(interpretation.counts?.unknown) || 0,
      abnormal: Number(interpretation.counts?.abnormal) || 0
    },
    rows,
    keyFindings,
    normalParameters,
    recommendations: Array.isArray(interpretation.recommendations)
      ? interpretation.recommendations
      : [],
    verification: {
      total: Number(verification.total) || rows.length,
      verified_count:
        verification.verified_count !== undefined
          ? Number(verification.verified_count)
          : rows.length - verificationItems.length,
      needs_verification_count:
        verification.needs_verification_count !== undefined
          ? Number(verification.needs_verification_count)
          : verificationItems.length,
      items: verificationItems
    },
    finalInterpretation: interpretation.final_interpretation || {
      headline: "",
      paragraphs: [],
      priority_findings: [],
      prompt_attention: false,
      discuss_with_doctor: "",
      disclaimer: LAB_DISCLAIMER
    },
    summary: clean(interpretation.summary) || clean(result?.reportSummary) || "",
    disclaimer: clean(interpretation.disclaimer) || LAB_DISCLAIMER,
    metadata: interpretation.metadata || {},
    reportId: result?.report_id || result?.analysisId || result?.recordId || "—",
    generatedAt: result?.date || result?.generated_at || ""
  };
}

const overallTone = (status) => {
  const value = clean(status).toLowerCase();
  if (value.includes("multiple")) return "critical";
  if (value.includes("some")) return "warning";
  if (value === "normal") return "normal";
  return "muted";
};

const StatusBadge = ({ status }) => {
  const meta = statusMeta(status);
  return (
    <span className={`lab-status lab-status-${meta.tone}`}>
      <span className="lab-status-dot" />
      {meta.label}
    </span>
  );
};

/* ------------------------------------------------------------------------- */
/* Screen view                                                               */
/* ------------------------------------------------------------------------- */
export function LabReport({ report }) {
  if (!report || !report.available) {
    return (
      <div className="lab-report">
        <section className="lab-card lab-empty-card">
          <AlertTriangle size={26} />
          <h3>No laboratory values detected</h3>
          <p>
            The uploaded document did not contain laboratory parameters that could be
            confidently extracted. Please check that the report is clear, complete and
            correctly oriented, or upload a higher-quality scan.
          </p>
        </section>
      </div>
    );
  }

  const abnormalRows = report.rows.filter(
    (row) => row.status === "HIGH" || row.status === "LOW"
  );
  const verification = report.verification || {};
  const final = report.finalInterpretation || {};

  return (
    <div className="lab-report">
      {/* 1. Blood Report Summary */}
      <section
        className={`lab-hero lab-hero-${overallTone(report.overallStatus)}`}
        id="section-lab-summary"
        aria-label="Blood report summary"
      >
        <div className="lab-hero-top">
          <span className="lab-hero-eyebrow">
            <Microscope size={14} />
            Blood Report Summary
          </span>
          <span className={`lab-overall-pill lab-overall-${overallTone(report.overallStatus)}`}>
            {report.overallStatus}
          </span>
        </div>

        <div className="lab-hero-counts">
          <div className="lab-count">
            <strong>{report.counts.total}</strong>
            <span>Parameters analysed</span>
          </div>
          <div className="lab-count high">
            <strong>{report.counts.high}</strong>
            <span>High</span>
          </div>
          <div className="lab-count low">
            <strong>{report.counts.low}</strong>
            <span>Low</span>
          </div>
          <div className="lab-count normal">
            <strong>{report.counts.normal}</strong>
            <span>Normal</span>
          </div>
          <div className="lab-count unknown">
            <strong>{report.counts.unknown}</strong>
            <span>Needs verification</span>
          </div>
        </div>

        {report.summary && <p className="lab-hero-summary">{report.summary}</p>}

        {report.keyFindings.length > 0 && (
          <div className="lab-hero-findings">
            <span className="lab-hero-findings-label">Most important abnormal findings</span>
            <div className="lab-chip-row">
              {report.keyFindings.slice(0, 6).map((item) => (
                <span
                  className={`lab-chip ${item.critical ? "critical" : ""}`}
                  key={`${item.displayName}-${item.status}`}
                >
                  {item.displayName}
                  <em>{item.status}</em>
                </span>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* 2. Detailed Blood Test Analysis */}
      <section className="lab-card" id="section-lab-details">
        <header className="lab-card-head">
          <span className="lab-icon-badge blue">
            <FileText size={18} />
          </span>
          <div>
            <h3>Detailed Blood Test Analysis</h3>
            <p>
              Every extracted parameter with its printed reference range and colour-coded
              status. Red = outside the range, green = within the range, grey = could not be
              determined.
            </p>
          </div>
        </header>

        <div className="lab-table-wrap">
          <table className="lab-table">
            <thead>
              <tr>
                <th>Test Name</th>
                <th>Result</th>
                <th>Reference Range</th>
                <th>Status</th>
                <th>Explanation</th>
              </tr>
            </thead>
            <tbody>
              {report.rows.map((row) => (
                <tr key={row.key} className={`lab-row-${row.statusMeta.tone}`}>
                  <td className="lab-test-name">
                    {row.displayName}
                    {row.needsVerification && (
                      <span className="lab-verify-flag" title="Requires manual verification">
                        verify
                      </span>
                    )}
                  </td>
                  <td className="lab-result">{row.valueText}</td>
                  <td className="lab-reference">{row.referenceText}</td>
                  <td>
                    <StatusBadge status={row.status} />
                  </td>
                  <td className="lab-explanation">
                    {row.interpretation?.explanation || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {abnormalRows.length > 0 && (
          <div className="lab-analysis-list">
            <h4 className="lab-subhead">
              Abnormal value analysis ({abnormalRows.length})
            </h4>
            {abnormalRows.map((row) => {
              const interp = row.interpretation || {};
              return (
                <article className="lab-analysis-card" key={`analysis-${row.key}`}>
                  <header className="lab-analysis-head">
                    <div>
                      <h5>{row.displayName}</h5>
                      <span className="lab-analysis-values">
                        {row.valueText}
                        <span className="lab-analysis-sep">•</span>
                        Reference: {row.referenceText}
                      </span>
                    </div>
                    <div className="lab-analysis-badges">
                      {row.critical && (
                        <span className="lab-critical-badge">
                          <ShieldAlert size={12} /> Prompt review
                        </span>
                      )}
                      <StatusBadge status={row.status} />
                    </div>
                  </header>

                  <div className="lab-abcd-grid">
                    <div className="lab-abcd-block">
                      <span className="lab-abcd-label">A. What is the problem?</span>
                      <p>{interp.problem || "—"}</p>
                    </div>
                    <div className="lab-abcd-block">
                      <span className="lab-abcd-label">B. What does it indicate?</span>
                      <p>{interp.indicates || "—"}</p>
                    </div>
                    <div className="lab-abcd-block">
                      <span className="lab-abcd-label">C. Possible reasons</span>
                      <ul>
                        {(interp.possible_reasons || []).map((reason) => (
                          <li key={reason}>{reason}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="lab-abcd-block">
                      <span className="lab-abcd-label">D. What should be done?</span>
                      <ul>
                        {(interp.next_steps || []).map((step) => (
                          <li key={step}>{step}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* 3. Key Health Findings */}
      <section className="lab-card" id="section-lab-key-findings">
        <header className="lab-card-head">
          <span className="lab-icon-badge amber">
            <ShieldAlert size={18} />
          </span>
          <div>
            <h3>Key Health Findings – Values Requiring Attention</h3>
            <p>Only out-of-range values are listed here, ordered by clinical priority.</p>
          </div>
        </header>

        {report.keyFindings.length === 0 ? (
          <div className="lab-notice success">
            <CheckCircle2 size={16} />
            <p>No out-of-range values were detected among the parameters that could be evaluated.</p>
          </div>
        ) : (
          <div className="lab-key-list">
            {report.keyFindings.map((item) => (
              <article
                className={`lab-key-card ${item.critical ? "critical" : ""}`}
                key={`${item.displayName}-${item.status}`}
              >
                <header>
                  <div>
                    <h5>{item.displayName}</h5>
                    <span className="lab-key-values">
                      {item.valueText} <span className="lab-analysis-sep">•</span> Reference:{" "}
                      {item.referenceText}
                    </span>
                  </div>
                  <div className="lab-key-badges">
                    {item.critical && (
                      <span className="lab-critical-badge">
                        <ShieldAlert size={12} /> Prompt review
                      </span>
                    )}
                    <StatusBadge status={item.status} />
                  </div>
                </header>
                <p className="lab-key-explanation">{item.explanation}</p>
                {item.indicates && (
                  <p className="lab-key-significance">
                    <strong>Possible significance:</strong> {item.indicates}
                  </p>
                )}
                {item.next_step && (
                  <p className="lab-key-next">
                    <strong>Recommended next step:</strong> {item.next_step}
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* 4. Normal Parameters */}
      <section className="lab-card" id="section-lab-normal">
        <header className="lab-card-head">
          <span className="lab-icon-badge green">
            <CheckCircle2 size={18} />
          </span>
          <div>
            <h3>Normal Parameters</h3>
            <p>Parameters that fall within the reference ranges printed on the report.</p>
          </div>
        </header>

        {report.normalParameters.length === 0 ? (
          <p className="lab-muted-text">No parameters were confirmed to be within range.</p>
        ) : (
          <div className="lab-normal-grid">
            {report.normalParameters.map((item) => (
              <div className="lab-normal-item" key={`${item.displayName}-normal`}>
                <span className="lab-normal-name">{item.displayName}</span>
                <span className="lab-normal-value">{item.valueText}</span>
                <span className="lab-normal-range">{item.referenceText}</span>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 5. Recommendations & Next Steps */}
      <section className="lab-card" id="section-lab-recommendations">
        <header className="lab-card-head">
          <span className="lab-icon-badge teal">
            <ListChecks size={18} />
          </span>
          <div>
            <h3>Recommendations &amp; Next Steps</h3>
            <p>Generated only from the abnormal values found in this report.</p>
          </div>
        </header>

        <ol className="lab-recommendations">
          {report.recommendations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ol>
        <p className="lab-footnote">
          This report does not prescribe medicines, supplements, dosages or treatment
          protocols. Any decision about further testing or treatment rests with a qualified
          healthcare professional.
        </p>
      </section>

      {/* 6. OCR Accuracy & Validation */}
      <section className="lab-card" id="section-lab-validation">
        <header className="lab-card-head">
          <span className="lab-icon-badge violet">
            <ClipboardCheck size={18} />
          </span>
          <div>
            <h3>OCR Accuracy &amp; Validation</h3>
            <p>
              Values are shown as read from the document. Uncertain values are flagged instead
              of being silently changed.
            </p>
          </div>
        </header>

        <div className="lab-validation-stats">
          <div>
            <strong>{verification.total}</strong>
            <span>Total extracted</span>
          </div>
          <div className="ok">
            <strong>{verification.verified_count}</strong>
            <span>Checked</span>
          </div>
          <div className={verification.needs_verification_count > 0 ? "warn" : "ok"}>
            <strong>{verification.needs_verification_count}</strong>
            <span>Require verification</span>
          </div>
        </div>

        {verification.items.length === 0 ? (
          <div className="lab-notice success">
            <CheckCircle2 size={16} />
            <p>
              No unit, value or reference-range inconsistencies were flagged for the extracted
              parameters. The original laboratory report should still be treated as the source
              of truth.
            </p>
          </div>
        ) : (
          <div className="lab-verify-list">
            {verification.items.map((item) => (
              <article className="lab-verify-item" key={`${item.displayName}-verify`}>
                <header>
                  <strong>{item.displayName}</strong>
                  <span>{item.valueText}</span>
                  <StatusBadge status={item.status} />
                </header>
                <ul>
                  {item.notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        )}

        <div className="lab-notice">
          <Info size={16} />
          <p>
            The extractor preserves the original test names, units and reference ranges. It
            never invents a missing range and never overwrites a measured value. Where the
            unit or range is unclear, the value is marked for manual review rather than being
            interpreted.
          </p>
        </div>
      </section>

      {/* 7. Final Clinical Interpretation */}
      <section className="lab-card lab-final-card" id="section-lab-final">
        <header className="lab-card-head">
          <span className="lab-icon-badge teal">
            <Stethoscope size={18} />
          </span>
          <div>
            <h3>Final Clinical Interpretation</h3>
            <p>A concise summary of the main abnormalities and what to discuss with your doctor.</p>
          </div>
        </header>

        {final.prompt_attention && (
          <div className="lab-notice danger">
            <ShieldAlert size={16} />
            <p>
              One or more values may require prompt medical evaluation. Please contact a
              healthcare professional without delay, especially if you have symptoms.
            </p>
          </div>
        )}

        {final.headline && <p className="lab-final-headline">{final.headline}</p>}

        {(final.paragraphs || []).map((paragraph) => (
          <p className="lab-final-paragraph" key={paragraph}>
            {paragraph}
          </p>
        ))}

        {final.priority_findings?.length > 0 && (
          <div className="lab-priority-row">
            <span>Priorities:</span>
            {final.priority_findings.map((name) => (
              <span className="lab-priority-chip" key={name}>
                {name}
              </span>
            ))}
          </div>
        )}

        {final.discuss_with_doctor && (
          <div className="lab-doctor-callout">
            <Stethoscope size={16} />
            <p>{final.discuss_with_doctor}</p>
          </div>
        )}

        <div className="lab-disclaimer-box">
          <AlertTriangle size={16} />
          <p>{report.disclaimer || LAB_DISCLAIMER}</p>
        </div>
      </section>
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* Print / PDF view                                                          */
/* ------------------------------------------------------------------------- */
export function LabReportPrint({ report, patientData }) {
  if (!report) return null;
  const final = report.finalInterpretation || {};
  const verification = report.verification || {};
  const patientName =
    patientData?.name || report.metadata?.patient_name || "Anonymous Patient";

  return (
    <>
      <div className="rep-sheet-header">
        <div className="rep-brand-col">
          <h2>MEDISCAN AI — LABORATORY REPORT INTERPRETATION</h2>
          <p>Plain-language blood report analysis • Not a definitive diagnosis</p>
        </div>
        <div className="rep-meta-col">
          <div><strong>Report ID:</strong> {report.reportId}</div>
          <div><strong>Generated:</strong> {report.generatedAt || "—"}</div>
          <div><strong>Category:</strong> Laboratory report</div>
        </div>
      </div>

      <div className="rep-patient-strip">
        <div><strong>Patient:</strong> {patientName}</div>
        <div><strong>Patient ID:</strong> {patientData?.patientId || "—"}</div>
        <div><strong>Parameters:</strong> {report.counts.total}</div>
        <div><strong>Status:</strong> {report.overallStatus}</div>
      </div>

      <div className="rep-section">
        <h4>BLOOD REPORT SUMMARY</h4>
        <div className="rep-lab-summary-grid">
          <div><strong>{report.counts.total}</strong><span>Analysed</span></div>
          <div className="high"><strong>{report.counts.high}</strong><span>High</span></div>
          <div className="low"><strong>{report.counts.low}</strong><span>Low</span></div>
          <div className="normal"><strong>{report.counts.normal}</strong><span>Normal</span></div>
          <div className="unknown"><strong>{report.counts.unknown}</strong><span>Verify</span></div>
        </div>
        <p className="rep-subtext" style={{ marginTop: "6px" }}>{report.summary}</p>
      </div>

      <div className="rep-section">
        <h4>DETAILED BLOOD TEST ANALYSIS</h4>
        <table className="rep-lab-table">
          <thead>
            <tr>
              <th>Test Name</th>
              <th>Result</th>
              <th>Reference Range</th>
              <th>Status</th>
              <th>Explanation</th>
            </tr>
          </thead>
          <tbody>
            {report.rows.map((row) => (
              <tr key={`print-${row.key}`}>
                <td className="rep-lab-test">{row.displayName}</td>
                <td>{row.valueText}</td>
                <td>{row.referenceText}</td>
                <td className={`rep-lab-status ${row.statusMeta.tone}`}>{row.status}</td>
                <td>{row.interpretation?.explanation || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {(report.keyFindings || []).length > 0 && (
        <div className="rep-section">
          <h4>KEY HEALTH FINDINGS — VALUES REQUIRING ATTENTION</h4>
          {report.keyFindings.map((item) => (
            <div className="rep-lab-key-block" key={`print-key-${item.displayName}-${item.status}`}>
              <div className="rep-lab-key-head">
                <strong>{item.displayName}</strong>
                <span>{item.valueText}</span>
                <span>Reference: {item.referenceText}</span>
                <span className={`rep-lab-status ${statusMeta(item.status).tone}`}>{item.status}</span>
                {item.critical && <span className="rep-lab-critical">PROMPT REVIEW</span>}
              </div>
              <p><strong>Explanation:</strong> {item.explanation}</p>
              {item.indicates && <p><strong>Possible significance:</strong> {item.indicates}</p>}
              {item.next_step && <p><strong>Recommended next step:</strong> {item.next_step}</p>}
            </div>
          ))}
        </div>
      )}

      <div className="rep-section">
        <h4>NORMAL PARAMETERS</h4>
        {report.normalParameters.length === 0 ? (
          <p className="rep-subtext">No parameters were confirmed to be within range.</p>
        ) : (
          <p className="rep-subtext">
            {report.normalParameters
              .map((item) => `${item.displayName} (${item.valueText})`)
              .join(" • ")}
          </p>
        )}
      </div>

      <div className="rep-section">
        <h4>RECOMMENDATIONS &amp; NEXT STEPS</h4>
        <ol className="rep-recs-list">
          {report.recommendations.map((item) => (
            <li key={`print-rec-${item}`}>{item}</li>
          ))}
        </ol>
        <p className="rep-subtext" style={{ marginTop: "4px" }}>
          No medicines, supplements, dosages or treatment protocols are prescribed by this
          report. Further testing and treatment decisions rest with a qualified healthcare
          professional.
        </p>
      </div>

      <div className="rep-section">
        <h4>OCR ACCURACY &amp; VALIDATION</h4>
        <div className="rep-lab-validation-row">
          <span>Total extracted: <strong>{verification.total}</strong></span>
          <span>Checked: <strong>{verification.verified_count}</strong></span>
          <span>Require verification: <strong>{verification.needs_verification_count}</strong></span>
        </div>
        {verification.items.length > 0 ? (
          verification.items.map((item) => (
            <p className="rep-subtext" key={`print-verify-${item.displayName}`}>
              <strong>{item.displayName}</strong> ({item.valueText}): {item.notes.join(" ")}
            </p>
          ))
        ) : (
          <p className="rep-subtext">
            No unit, value or reference-range inconsistencies were flagged. The original
            laboratory report remains the source of truth.
          </p>
        )}
      </div>

      <div className="rep-section">
        <h4>FINAL CLINICAL INTERPRETATION</h4>
        {final.prompt_attention && (
          <p className="rep-lab-prompt">
            One or more values may require prompt medical evaluation. Please contact a
            healthcare professional without delay.
          </p>
        )}
        {final.headline && <p className="rep-subtext"><strong>{final.headline}</strong></p>}
        {(final.paragraphs || []).map((paragraph) => (
          <p className="rep-subtext" key={`print-final-${paragraph}`}>{paragraph}</p>
        ))}
        {final.discuss_with_doctor && (
          <p className="rep-subtext"><strong>Discuss with your doctor:</strong> {final.discuss_with_doctor}</p>
        )}
      </div>

      <div className="rep-section">
        <h4>MEDICAL DISCLAIMER</h4>
        <div className="rep-disclaimer-box" style={{ marginTop: 0 }}>
          {report.disclaimer || LAB_DISCLAIMER}
        </div>
      </div>

      <div className="rep-verified-seal-row">
        <div className="rep-audit-seal">
          <span className="seal-check">✓</span>
          <div>
            <strong>MEDISCAN AI LABORATORY INTERPRETER</strong>
            <div className="seal-sub">
              Deterministic interpretation • Not a medical diagnosis
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------------- */
/* Plain-text export (copy button)                                           */
/* ------------------------------------------------------------------------- */
export function labReportToText(report) {
  if (!report) return "";
  const lines = [];
  lines.push("MEDISCAN AI — LABORATORY REPORT INTERPRETATION");
  lines.push("==================================================");
  lines.push(`Overall status: ${report.overallStatus}`);
  lines.push(
    `Parameters analysed: ${report.counts.total} | High: ${report.counts.high} | Low: ${report.counts.low} | Normal: ${report.counts.normal} | Needs verification: ${report.counts.unknown}`
  );
  if (report.summary) lines.push(`Summary: ${report.summary}`);
  lines.push("");
  lines.push("DETAILED BLOOD TEST ANALYSIS");
  report.rows.forEach((row) => {
    lines.push(
      `- ${row.displayName}: ${row.valueText} | Reference: ${row.referenceText} | Status: ${row.status}`
    );
  });
  lines.push("");
  lines.push("KEY HEALTH FINDINGS — VALUES REQUIRING ATTENTION");
  if (report.keyFindings.length === 0) {
    lines.push("- No out-of-range values were detected among the evaluated parameters.");
  } else {
    report.keyFindings.forEach((item) => {
      lines.push(`- ${item.displayName} (${item.valueText}, ${item.status})`);
      lines.push(`  Explanation: ${item.explanation}`);
      if (item.indicates) lines.push(`  Possible significance: ${item.indicates}`);
      if (item.next_step) lines.push(`  Next step: ${item.next_step}`);
    });
  }
  lines.push("");
  lines.push("NORMAL PARAMETERS");
  lines.push(
    report.normalParameters.length > 0
      ? report.normalParameters.map((item) => `${item.displayName} (${item.valueText})`).join(", ")
      : "None confirmed."
  );
  lines.push("");
  lines.push("RECOMMENDATIONS & NEXT STEPS");
  report.recommendations.forEach((item, index) => lines.push(`${index + 1}. ${item}`));
  lines.push("");
  lines.push("OCR ACCURACY & VALIDATION");
  lines.push(
    `Total: ${report.verification.total} | Checked: ${report.verification.verified_count} | Require verification: ${report.verification.needs_verification_count}`
  );
  report.verification.items.forEach((item) => {
    lines.push(`- ${item.displayName} (${item.valueText}): ${item.notes.join(" ")}`);
  });
  lines.push("");
  lines.push("FINAL CLINICAL INTERPRETATION");
  const final = report.finalInterpretation || {};
  if (final.headline) lines.push(final.headline);
  (final.paragraphs || []).forEach((paragraph) => lines.push(paragraph));
  if (final.discuss_with_doctor) lines.push(final.discuss_with_doctor);
  lines.push("");
  lines.push("DISCLAIMER");
  lines.push(report.disclaimer || LAB_DISCLAIMER);
  lines.push("==================================================");
  return lines.join("\n");
}
