import React, { useEffect, useState } from "react";
import { fetchRunDetail, fetchRuns, RunMode, RunReport, RunSummary } from "../api";
import { RunResults } from "./RunResults";

interface RunHistoryProps {
  token?: string;
}

export const RunHistory: React.FC<RunHistoryProps> = ({ token }) => {
  const [filter, setFilter] = useState<"all" | RunMode>("all");
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selected, setSelected] = useState<RunReport | null>(null);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchRuns(filter === "all" ? undefined : filter, token);
      setRuns(list);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [filter]);

  const inspectRun = async (key: string) => {
    try {
      const detail = await fetchRunDetail(key, token);
      setSelected(detail);
      setSelectedKey(key);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div>
      <div className="cv-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <h2 className="cv-card-title" style={{ margin: 0 }}>
            Stored Run Reports (Bucket History)
          </h2>
          <div style={{ display: "flex", gap: 8 }}>
            <div className="cv-mode-toggle">
              {(["all", "dry", "live"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  className={`cv-mode-btn ${filter === m ? "selected" : ""}`}
                  onClick={() => setFilter(m)}
                >
                  {m === "all" ? "All" : m === "dry" ? "Dry Runs" : "Live Runs"}
                </button>
              ))}
            </div>
            <button type="button" className="cv-btn-secondary" onClick={load}>
              Refresh
            </button>
          </div>
        </div>

        {error && <p style={{ color: "var(--cv-danger)" }}>{error}</p>}
        {loading ? (
          <p style={{ color: "var(--cv-text-muted)" }}>Loading run history...</p>
        ) : runs.length === 0 ? (
          <p style={{ color: "var(--cv-text-muted)" }}>
            No stored runs found yet. Execute a Dry Run or Live Discovery search to generate JSON reports.
          </p>
        ) : (
          <table className="cv-table">
            <thead>
              <tr>
                <th>Run ID</th>
                <th>Mode</th>
                <th>PII Field</th>
                <th>Search Value</th>
                <th>Rows Found</th>
                <th>Started</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.storage_key}>
                  <td>
                    <code>{r.run_id}</code>
                  </td>
                  <td>
                    <span className={`cv-status-pill ${r.mode}`}>{r.mode.toUpperCase()}</span>
                  </td>
                  <td>{r.field}</td>
                  <td>{r.search_value}</td>
                  <td>
                    <strong>{r.total_rows_found}</strong> ({r.locations_matched} locs)
                  </td>
                  <td style={{ fontSize: 12, color: "var(--cv-text-muted)" }}>{r.started_at}</td>
                  <td>
                    <button type="button" className="cv-btn-secondary" onClick={() => inspectRun(r.storage_key)}>
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {selected && (
        <RunResults
          statusText={`Loaded archived ${selected.mode.toUpperCase()} report`}
          isRunning={false}
          matches={selected.matches}
          finalReport={selected}
          savedKey={selectedKey}
          errorText={null}
        />
      )}
    </div>
  );
};
