import React from "react";
import { PiiFieldType, RunMode } from "../api";

interface SearchPanelProps {
  activeField: PiiFieldType | null;
  values: {
    email: string;
    ssn: string;
    birthdate: string;
    address: string;
    first_name: string;
    last_name: string;
  };
  mode: RunMode;
  isRunning: boolean;
  onFieldChange: (field: keyof SearchPanelProps["values"], val: string) => void;
  onModeChange: (mode: RunMode) => void;
  onClear: () => void;
  onRun: () => void;
}

export const SearchPanel: React.FC<SearchPanelProps> = ({
  activeField,
  values,
  mode,
  isRunning,
  onFieldChange,
  onModeChange,
  onClear,
  onRun,
}) => {
  const isDisabled = (field: PiiFieldType) => activeField !== null && activeField !== field;
  const canSubmit =
    !isRunning &&
    activeField !== null &&
    (activeField === "full_name"
      ? Boolean(values.first_name.trim() || values.last_name.trim())
      : Boolean(values[activeField].trim()));

  return (
    <div className="cv-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <h2 className="cv-card-title" style={{ margin: 0 }}>
          Single-Field PII Discovery Search
        </h2>
        {activeField && (
          <button type="button" className="cv-btn-secondary" onClick={onClear} disabled={isRunning}>
            Clear Selection
          </button>
        )}
      </div>

      <p style={{ fontSize: 13, color: "var(--cv-text-muted)", marginTop: 0, marginBottom: 16 }}>
        Enter a value in <strong>one</strong> PII field below. Once you begin typing, all other fields are greyed out
        to enforce a focused single-field search across discovered{" "}
        <code>HOST.DB.SCHEMA.LOCATION</code> targets.
      </p>

      <div className="cv-field-grid">
        <div className={`cv-field ${activeField === "email" ? "active" : ""} ${isDisabled("email") ? "greyed-out" : ""}`}>
          <label htmlFor="pii-email">
            Email Address
            <span className="cv-tag-pill">EMAIL</span>
          </label>
          <input
            id="pii-email"
            type="email"
            className="cv-input"
            placeholder="janedoe@somedomain.com"
            value={values.email}
            disabled={isRunning || isDisabled("email")}
            onChange={(e) => onFieldChange("email", e.target.value)}
          />
        </div>

        <div className={`cv-field ${activeField === "ssn" ? "active" : ""} ${isDisabled("ssn") ? "greyed-out" : ""}`}>
          <label htmlFor="pii-ssn">
            Social Security Number (SSN)
            <span className="cv-tag-pill">PII.SSN</span>
          </label>
          <input
            id="pii-ssn"
            type="text"
            className="cv-input"
            placeholder="123-45-6789"
            value={values.ssn}
            disabled={isRunning || isDisabled("ssn")}
            onChange={(e) => onFieldChange("ssn", e.target.value)}
          />
        </div>

        <div
          className={`cv-field ${activeField === "birthdate" ? "active" : ""} ${
            isDisabled("birthdate") ? "greyed-out" : ""
          }`}
        >
          <label htmlFor="pii-birthdate">
            Birthdate
            <span className="cv-tag-pill">PII.DOB</span>
          </label>
          <input
            id="pii-birthdate"
            type="text"
            className="cv-input"
            placeholder="1990-04-15"
            value={values.birthdate}
            disabled={isRunning || isDisabled("birthdate")}
            onChange={(e) => onFieldChange("birthdate", e.target.value)}
          />
        </div>

        <div
          className={`cv-field ${activeField === "address" ? "active" : ""} ${
            isDisabled("address") ? "greyed-out" : ""
          }`}
        >
          <label htmlFor="pii-address">
            Street / Physical Address
            <span className="cv-tag-pill">PII.ADDRESS</span>
          </label>
          <input
            id="pii-address"
            type="text"
            className="cv-input"
            placeholder="742 Evergreen Terrace, Springfield"
            value={values.address}
            disabled={isRunning || isDisabled("address")}
            onChange={(e) => onFieldChange("address", e.target.value)}
          />
        </div>

        <div
          className={`cv-field ${activeField === "full_name" ? "active" : ""} ${
            isDisabled("full_name") ? "greyed-out" : ""
          }`}
          style={{ gridColumn: "1 / -1" }}
        >
          <label>
            First + Last Name
            <span className="cv-tag-pill">PII.NAME / FIRST_NAME + LAST_NAME</span>
          </label>
          <div className="cv-name-pair">
            <input
              aria-label="First Name"
              type="text"
              className="cv-input"
              placeholder="First name (e.g. Jane)"
              value={values.first_name}
              disabled={isRunning || isDisabled("full_name")}
              onChange={(e) => onFieldChange("first_name", e.target.value)}
            />
            <input
              aria-label="Last Name"
              type="text"
              className="cv-input"
              placeholder="Last name (e.g. Doe)"
              value={values.last_name}
              disabled={isRunning || isDisabled("full_name")}
              onChange={(e) => onFieldChange("last_name", e.target.value)}
            />
          </div>
        </div>
      </div>

      <div className="cv-actions">
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontSize: 13, fontWeight: 600 }}>Execution Mode:</span>
          <div className="cv-mode-toggle" role="group" aria-label="Execution Mode">
            <button
              type="button"
              className={`cv-mode-btn ${mode === "dry" ? "selected" : ""}`}
              onClick={() => onModeChange("dry")}
              disabled={isRunning}
            >
              Dry Run (Simulated)
            </button>
            <button
              type="button"
              className={`cv-mode-btn ${mode === "live" ? "selected" : ""}`}
              onClick={() => onModeChange("live")}
              disabled={isRunning}
            >
              Live Run (SELECT * Discovery)
            </button>
          </div>
        </div>

        <button type="button" className="cv-btn-primary" onClick={onRun} disabled={!canSubmit}>
          {isRunning ? "Scanning Datastores..." : mode === "dry" ? "Run Dry Simulation" : "Run Live Discovery"}
        </button>
      </div>
    </div>
  );
};
