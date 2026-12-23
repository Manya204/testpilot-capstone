import type { ReactNode } from "react";
import { errorMessage } from "../api/client";

/** Loading indicator announced to assistive tech. */
export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <p role="status" className="state state-loading">
      {label}
    </p>
  );
}

/** Empty-result message. */
export function EmptyState({ message, children }: { message: string; children?: ReactNode }) {
  return (
    <div className="state state-empty">
      <p>{message}</p>
      {children}
    </div>
  );
}

/** Error message with optional retry. Handles 401/403 wording via errorMessage. */
export function ErrorMessage({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div role="alert" className="state state-error">
      <p>{errorMessage(error)}</p>
      {onRetry && (
        <button type="button" className="btn" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

/** Max records fetched for dropdowns/checklists (the backend's page-size cap). */
export const PICKER_LIMIT = 100;

/** Visible warning when a picker shows only the first PICKER_LIMIT of `total` records (QA M-2). */
export function PickerLimitNotice({ total, what }: { total: number; what: string }) {
  if (total <= PICKER_LIMIT) return null;
  return (
    <p className="hint" role="note">
      Only the first {PICKER_LIMIT} of {total} {what} are listed here. Use the {what} page to find the rest.
    </p>
  );
}

/** Success/info banner. */
export function Notice({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="notice">
      {children}
    </p>
  );
}
