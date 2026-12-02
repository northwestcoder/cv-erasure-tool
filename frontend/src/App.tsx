import React, { useEffect, useState } from "react";
import {
  fetchHealth,
  LocationMatch,
  PiiFieldType,
  RunMode,
  RunReport,
  startSearchStream,
} from "./api";
import { RunHistory } from "./components/RunHistory";
import { RunResults } from "./components/RunResults";
import { SearchPanel } from "./components/SearchPanel";
import { SettingsPanel } from "./components/SettingsPanel";

type NavTab = "search" | "history" | "settings";

const INITIAL_VALUES = {
  email: "",
  ssn: "",
  birthdate: "",
  address: "",
  first_name: "",
  last_name: "",
};

export default function App() {
  const [tab, setTab] = useState<NavTab>("search");
  const [storageBackend, setStorageBackend] = useState("local");
  const [authRequired, setAuthRequired] = useState(false);
  const [token, setToken] = useState("");

  const [values, setValues] = useState(INITIAL_VALUES);
  const [activeField, setActiveField] = useState<PiiFieldType | null>(null);
  const [mode, setMode] = useState<RunMode>("dry");
  const [isRunning, setIsRunning] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [matches, setMatches] = useState<LocationMatch[]>([]);
  const [finalReport, setFinalReport] = useState<RunReport | null>(null);
  const [savedKey, setSavedKey] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setStorageBackend(h.storage_backend);
        setAuthRequired(h.auth_required);
      })
      .catch(() => {});
  }, []);

  const handleFieldChange = (key: keyof typeof INITIAL_VALUES, val: string) => {
    const next = { ...values, [key]: val };
    setValues(next);

    if (key === "first_name" || key === "last_name") {
      if (next.first_name.trim() || next.last_name.trim()) {
        setActiveField("full_name");
      } else {
        setActiveField(null);
      }
      return;
    }

    if (val.trim()) {
      setActiveField(key);
    } else {
      setActiveField(null);
    }
  };

  const handleClear = () => {
    setValues(INITIAL_VALUES);
    setActiveField(null);
  };

  const handleRun = async () => {
    if (!activeField) return;
    setIsRunning(true);
    setMatches([]);
    setFinalReport(null);
    setSavedKey(null);
    setErrorText(null);
    setStatusText("Initializing search...");

    try {
      await startSearchStream(
        {
          field: activeField,
          value: activeField === "full_name" ? undefined : values[activeField].trim(),
          first_name: activeField === "full_name" ? values.first_name.trim() : undefined,
          last_name: activeField === "full_name" ? values.last_name.trim() : undefined,
          mode,
        },
        {
          onStatus: (msg) => setStatusText(msg),
          onDatastore: (ds) => setStatusText(`Scanning datastore ${ds.datastore_name} (${ds.db_type})...`),
          onMatch: (match) => setMatches((prev) => [...prev, match]),
          onComplete: (payload) => {
            setFinalReport(payload.report);
            setSavedKey(payload.storage_key);
            setStatusText(
              `Finished scanning ${payload.report.datastores_scanned} datastore(s) — ${payload.report.total_rows_found} matching row(s) found.`
            );
          },
          onError: (err) => setErrorText(err),
        },
        token || undefined
      );
    } catch (e) {
      setErrorText((e as Error).message);
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div>
      <header className="cv-header">
        <div className="cv-header-left">
          <img src="/commvault-logo.svg" alt="Commvault" className="cv-logo" />
          <div className="cv-header-divider" />
          <span className="cv-product-title">Data Access Manager — PII Erasure &amp; Discovery</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          {authRequired && (
            <input
              type="password"
              className="cv-input"
              placeholder="Access Token"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              style={{ width: 180, padding: "5px 9px", fontSize: 12 }}
            />
          )}
          <span className="cv-header-badge">Storage: {storageBackend.toUpperCase()}</span>
        </div>
      </header>

      <div className="cv-shell">
        <aside className="cv-sidebar">
          <div>
            <div className="cv-nav-section-title">Data Access Manager</div>
            <button
              type="button"
              className={`cv-nav-item ${tab === "search" ? "active" : ""}`}
              onClick={() => setTab("search")}
            >
              PII Discovery Search
            </button>
            <button
              type="button"
              className={`cv-nav-item ${tab === "history" ? "active" : ""}`}
              onClick={() => setTab("history")}
            >
              Run History &amp; Reports
            </button>
            <button
              type="button"
              className={`cv-nav-item ${tab === "settings" ? "active" : ""}`}
              onClick={() => setTab("settings")}
            >
              Connection Settings
            </button>
          </div>

          <div className="cv-sidebar-links">
            <div className="cv-nav-section-title" style={{ padding: 0 }}>
              Documentation
            </div>
            <a
              href="https://documentation.commvault.com/v11/software/introduction_to_data_access_manager.html"
              target="_blank"
              rel="noreferrer"
            >
              Data Access Manager Overview
            </a>
            <a
              href="https://documentation.commvault.com/v11/software/api_reference.html"
              target="_blank"
              rel="noreferrer"
            >
              Commvault API Reference
            </a>
          </div>
        </aside>

        <main className="cv-main">
          <div className="cv-breadcrumb">Commvault Cloud &gt; Secure &gt; Data Access Manager &gt; cv-erasure-tool</div>
          <h1 className="cv-page-title">
            {tab === "search" && "PII Discovery & Opt-Out Reporting"}
            {tab === "history" && "Dry Run & Live Discovery History"}
            {tab === "settings" && "Datastore & API Configuration"}
          </h1>
          <p className="cv-page-subtitle">
            {tab === "search" &&
              "Search across all Commvault Data Access Manager (formerly Satori) inventory locations for a single PII attribute and generate audit-ready JSON reports."}
            {tab === "history" &&
              "Browse, inspect, and download JSON reports from previous Dry Runs and Live Discovery scans stored in your cloud bucket."}
            {tab === "settings" &&
              "Manage Commvault DAM API credentials, tag mappings, and database connection parameters."}
          </p>

          {tab === "search" && (
            <>
              <SearchPanel
                activeField={activeField}
                values={values}
                mode={mode}
                isRunning={isRunning}
                onFieldChange={handleFieldChange}
                onModeChange={setMode}
                onClear={handleClear}
                onRun={handleRun}
              />
              <RunResults
                statusText={statusText}
                isRunning={isRunning}
                matches={matches}
                finalReport={finalReport}
                savedKey={savedKey}
                errorText={errorText}
              />
            </>
          )}

          {tab === "history" && <RunHistory token={token || undefined} />}
          {tab === "settings" && <SettingsPanel token={token || undefined} />}
        </main>
      </div>
    </div>
  );
}
