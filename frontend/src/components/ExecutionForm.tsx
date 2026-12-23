import { FormEvent, useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { testCasesApi } from "../api/endpoints";
import { RESULTS } from "../api/types";
import type { Execution, Result } from "../api/types";
import { hasErrors, validateExecution, type Errors } from "../lib/validation";
import { SelectField, TextAreaField, TextField } from "./Fields";

/** Records an immutable execution for a test case (POST /test-cases/{id}/executions). */
export function ExecutionForm({ testCaseId, onSaved }: { testCaseId: number; onSaved: (execution: Execution) => void }) {
  const [result, setResult] = useState<Result>("Pass");
  const [environment, setEnvironment] = useState("");
  const [buildVersion, setBuildVersion] = useState("");
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateExecution({ environment, build_version: buildVersion, notes });
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      const saved = await testCasesApi.record(testCaseId, {
        result,
        environment: environment.trim(),
        build_version: buildVersion.trim(),
        notes,
      });
      setEnvironment("");
      setBuildVersion("");
      setNotes("");
      onSaved(saved);
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="form" onSubmit={onSubmit} noValidate aria-label="Record execution">
      <h3>Record execution</h3>
      <SelectField label="Result" value={result} options={RESULTS} onChange={(v) => v && setResult(v)} required />
      <TextField label="Environment" value={environment} onChange={setEnvironment} error={errors.environment} />
      <TextField label="Build version" value={buildVersion} onChange={setBuildVersion} error={errors.build_version} />
      <TextAreaField label="Notes" value={notes} onChange={setNotes} error={errors.notes} />
      {formError && (
        <p role="alert" className="field-error">
          {formError}
        </p>
      )}
      <button type="submit" className="btn btn-primary" disabled={saving}>
        {saving ? "Recording…" : "Record result"}
      </button>
    </form>
  );
}
