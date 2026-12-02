import React from "react";
import { LocationMatch, RunReport } from "../api";

interface RunResultsProps {
  statusText: string;
  isRunning: boolean;
  matches: LocationMatch[];
  finalReport: RunReport | null;
  savedKey: string | null;
  errorText: string | null;
}

export const RunResults: React.FC<RunResultsProps> = ({
  statusText,
  isRunning,
  matches,
  finalReport,
  savedKey,
  errorText,
}) => {
  if (!isRunning && matches.length === 0 && !finalReport && !errorText) {
    return null;
  }

  const downloadJson = () => {
    if (!finalReport) return;
    const blob = new Blob([JSON.stringify(finalReport, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${finalReport.run_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="cv-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <h2 className="cv-card-title" style={{ margin: 0 }}>
          Discovery Results {finalReport ? `(${finalReport.run_id})` : ""}
        </h2>
        {finalReport && (
          <button type="button" className="cv-btn-secondary" onClick={downloadJson}>
            Download JSON Report
          </button>
        )}
      </div>

      {statusText && (
        <div className="cv-callout" style={{ marginBottom: 16 }}>
          <strong>Status:</strong> {statusText}
          {savedKey && (
            <div style={{ marginTop: 4, fontSize: 12, color: "var(--cv-text-muted)" }}>
              Persisted to bucket key: <code>{savedKey}</code>
            </div>
          )}
        </div>
      )}

      {errorText && (
        <div className="cv-callout" style={{ borderLeftColor: "var(--cv-danger)", background: "var(--cv-danger-bg)" }}>
          <strong style={{ color: "var(--cv-danger)" }}>Error:</strong> {errorText}
        </div>
      )}

      {matches.length > 0 && (
        <div style={{ overflowX: "auto" }}>
          <table className="cv-table">
            <thead>
              <tr>
                <th>Datastore</th>
                <th>Location (HOST::DB.SCHEMA.TABLE.COL)</th>
                <th>Tag</th>
                <th>Rows</th>
                <th>Query &amp; Recommended Remediation SQL</th>
              </tr>
            </thead>
            <tbody>
              {matches.map((m, idx) => (
                <tr key={`${m.full_location}-${idx}`}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{m.datastore_name}</div>
                    <div style={{ fontSize: 12, color: "var(--cv-text-muted)" }}>{m.db_type}</div>
                  </td>
                  <td>
                    <code>{m.full_location}</code>
                  </td>
                  <td>
                    <span className="cv-tag-pill">{m.matched_tag}</span>
                  </td>
                  <td>
                    {m.error ? (
                      <span className="cv-status-pill error">Error</span>
                    ) : (
                      <strong>{m.row_count}</strong>
                    )}
                  </td>
                  <td style={{ minWidth: 320 }}>
                    <code className="cv-code" style={{ marginBottom: 6 }}>
                      {m.sql_query}
                    </code>
                    <code className="cv-code" style={{ color: "#9a6700", background: "#fffdf0" }}>
                      {m.remediation_sql}
                    </code>
                    {m.error && (
                      <div style={{ color: "var(--cv-danger)", fontSize: 12, marginTop: 4 }}>{m.error}</div>
                    )}
                    {m.rows.length > 0 && (
                      <details style={{ marginTop: 6 }}>
                        <summary style={{ cursor: "pointer", fontSize: 12, color: "var(--cv-link)" }}>
                          View {m.rows.length} matched row(s)
                        </summary>
                        <pre className="cv-code" style={{ marginTop: 6 }}>
                          {JSON.stringify(m.rows, null, 2)}
                        </pre>
                      </details>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
