import React, { useEffect, useState } from "react";
import { ConnectionsConfig, fetchConfig, saveConfig } from "../api";

interface SettingsPanelProps {
  token?: string;
}

export const SettingsPanel: React.FC<SettingsPanelProps> = ({ token }) => {
  const [rawJson, setRawJson] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const cfg = await fetchConfig(token);
        setRawJson(JSON.stringify(cfg, null, 2));
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoading(false);
      }
    })();
  }, [token]);

  const handleSave = async () => {
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const parsed = JSON.parse(rawJson) as ConnectionsConfig;
      await saveConfig(parsed, token);
      setMessage("Saved config/connections.json to backend storage bucket.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="cv-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <h2 className="cv-card-title" style={{ margin: 0 }}>
          Connection Configuration (<code>config/connections.json</code>)
        </h2>
        <button type="button" className="cv-btn-primary" onClick={handleSave} disabled={loading || saving}>
          {saving ? "Saving..." : "Save Configuration"}
        </button>
      </div>

      <p style={{ fontSize: 13, color: "var(--cv-text-muted)", marginTop: 0 }}>
        Configure your Commvault Data Access Manager API host, service account credentials, PII tag mappings, and
        target database credentials. Stored directly as JSON in the configured cloud bucket.
      </p>

      {message && (
        <div className="cv-callout" style={{ borderLeftColor: "var(--cv-success)", background: "var(--cv-success-bg)" }}>
          {message}
        </div>
      )}
      {error && (
        <div className="cv-callout" style={{ borderLeftColor: "var(--cv-danger)", background: "var(--cv-danger-bg)" }}>
          {error}
        </div>
      )}

      {loading ? (
        <p>Loading configuration...</p>
      ) : (
        <textarea
          aria-label="connections.json editor"
          value={rawJson}
          onChange={(e) => setRawJson(e.target.value)}
          rows={24}
          style={{
            width: "100%",
            fontFamily: "var(--cv-mono)",
            fontSize: 13,
            padding: 12,
            borderRadius: 6,
            border: "1px solid var(--cv-border)",
            background: "var(--cv-code-bg)",
          }}
        />
      )}
    </div>
  );
};
