import { useState } from "react";
import { saveBlob } from "../api/client";
import { exportsApi, type ExportName } from "../api/endpoints";
import { ErrorMessage, Notice } from "../components/Feedback";

const REPORTS: { name: ExportName; label: string; description: string }[] = [
  { name: "requirements", label: "Requirements", description: "All requirements with priority, status and linked test case count." },
  { name: "test-cases", label: "Test cases", description: "All test cases with priority and status." },
  { name: "executions", label: "Executions", description: "Execution history with results, environment and build." },
  { name: "defects", label: "Defects", description: "All defects with severity, status and assignment." },
  { name: "traceability", label: "Traceability matrix", description: "Requirement × test case rows with latest result and open defects." },
];

/** CSV report downloads; the bearer token is sent in a header, never in the URL (FR-EXP). */
export function ReportsPage() {
  const [busy, setBusy] = useState<ExportName | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [done, setDone] = useState<string | null>(null);

  async function download(name: ExportName) {
    setBusy(name);
    setError(null);
    setDone(null);
    try {
      const { blob, filename } = await exportsApi.download(name);
      saveBlob(blob, filename);
      setDone(`Downloaded ${filename}.`);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }

  return (
    <section aria-labelledby="rep-title">
      <h1 id="rep-title">Reports</h1>
      <p>Export the current data as CSV. Spreadsheet formulas are neutralised for common cases.</p>
      <p className="hint">
        Open downloaded files in Protected View or import them as text; do not enable macros or external content. Exports are
        always unfiltered.
      </p>
      {done && <Notice>{done}</Notice>}
      {error !== null && <ErrorMessage error={error} />}
      <ul className="report-list">
        {REPORTS.map((r) => (
          <li key={r.name} className="card">
            <h2>{r.label}</h2>
            <p>{r.description}</p>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy !== null}
              aria-label={`Export ${r.label} CSV`}
              onClick={() => void download(r.name)}
            >
              {busy === r.name ? "Exporting…" : "Export CSV"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
