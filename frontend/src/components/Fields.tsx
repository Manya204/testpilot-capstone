import { useId, type ReactNode } from "react";

interface BaseProps {
  label: string;
  error?: string;
  hint?: string;
  required?: boolean;
}

function describedBy(id: string, error?: string, hint?: string): string | undefined {
  const ids = [error ? `${id}-error` : null, hint ? `${id}-hint` : null].filter(Boolean);
  return ids.length ? ids.join(" ") : undefined;
}

function Wrapper({ id, label, error, hint, required, children }: BaseProps & { id: string; children: ReactNode }) {
  return (
    <div className={`field${error ? " field-invalid" : ""}`}>
      <label htmlFor={id}>
        {label}
        {required && <span aria-hidden="true"> *</span>}
      </label>
      {children}
      {hint && (
        <p id={`${id}-hint`} className="field-hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="field-error">
          {error}
        </p>
      )}
    </div>
  );
}

interface TextFieldProps extends BaseProps {
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "password" | "email" | "datetime-local" | "date";
  autoComplete?: string;
  maxLength?: number;
}

/** Labelled text input with inline validation message. */
export function TextField({ label, error, hint, required, value, onChange, type = "text", autoComplete, maxLength }: TextFieldProps) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} error={error} hint={hint} required={required}>
      <input
        id={id}
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        aria-required={required || undefined}
        autoComplete={autoComplete}
        maxLength={maxLength}
      />
    </Wrapper>
  );
}

interface TextAreaFieldProps extends BaseProps {
  value: string;
  onChange: (value: string) => void;
  rows?: number;
}

/** Labelled textarea with inline validation message. */
export function TextAreaField({ label, error, hint, required, value, onChange, rows = 3 }: TextAreaFieldProps) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} error={error} hint={hint} required={required}>
      <textarea
        id={id}
        rows={rows}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        aria-required={required || undefined}
      />
    </Wrapper>
  );
}

interface SelectFieldProps<T extends string> extends BaseProps {
  value: T | "";
  options: readonly T[];
  onChange: (value: T | "") => void;
  /** When set, adds a leading option with this text and an empty value (used for filters). */
  placeholder?: string;
}

/** Labelled select. */
export function SelectField<T extends string>({ label, error, hint, required, value, options, onChange, placeholder }: SelectFieldProps<T>) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} error={error} hint={hint} required={required}>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value as T | "")}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    </Wrapper>
  );
}
