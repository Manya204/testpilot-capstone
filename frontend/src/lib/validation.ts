/** Client-side validation mirroring backend/app/schemas (server remains the authority). */

export type Errors = Record<string, string>;

const USERNAME = /^[A-Za-z0-9_.-]+$/;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function title(value: string, errors: Errors, field = "title"): void {
  const v = value.trim();
  if (!v) errors[field] = "Title is required.";
  else if (v.length > 200) errors[field] = "Title must be 200 characters or fewer.";
}

function required(value: string, errors: Errors, field: string, label: string): void {
  const v = value.trim();
  if (!v) errors[field] = `${label} is required.`;
  else if (v.length > 5000) errors[field] = `${label} must be 5000 characters or fewer.`;
}

/**
 * Length check mirroring the backend: ShortText (environment, build) is stripped before measuring,
 * LongText (description, preconditions, notes) is measured as-is.
 */
function maxLen(value: string, errors: Errors, field: string, label: string, max: number, stripped = false): void {
  const length = stripped ? value.trim().length : value.length;
  if (length > max) errors[field] = `${label} must be ${max} characters or fewer.`;
}

/** Parse an optional positive integer id: "" → null, invalid → undefined. */
export function parseOptionalId(text: string): number | null | undefined {
  const t = text.trim();
  if (t === "") return null;
  if (!/^\d+$/.test(t) || Number(t) < 1) return undefined;
  return Number(t);
}

/** Filter input → positive whole number, or "" (no filter) for blank/invalid input. */
export function positiveInt(text: string): number | "" {
  return parseOptionalId(text) ?? "";
}

export function validateLogin(username: string, password: string): Errors {
  const errors: Errors = {};
  if (!username.trim()) errors.username = "Username is required.";
  else if (username.length > 50) errors.username = "Username must be 50 characters or fewer.";
  if (!password) errors.password = "Password is required.";
  else if (password.length > 128) errors.password = "Password must be 128 characters or fewer.";
  return errors;
}

export function validateNewPassword(password: string, field = "new_password"): Errors {
  const errors: Errors = {};
  if (password.length < 12) errors[field] = "Password must be at least 12 characters.";
  else if (password.length > 128) errors[field] = "Password must be 128 characters or fewer.";
  return errors;
}

export function validateChangePassword(current: string, next: string, confirm: string): Errors {
  const errors: Errors = { ...validateNewPassword(next) };
  if (!current) errors.current_password = "Current password is required.";
  if (!errors.new_password && next !== confirm) errors.confirm = "Passwords do not match.";
  return errors;
}

export function validateRequirement(v: { title: string; description: string }): Errors {
  const errors: Errors = {};
  title(v.title, errors);
  maxLen(v.description, errors, "description", "Description", 5000);
  return errors;
}

export function validateTestCase(v: {
  title: string;
  preconditions: string;
  steps: string;
  expected_result: string;
}): Errors {
  const errors: Errors = {};
  title(v.title, errors);
  maxLen(v.preconditions, errors, "preconditions", "Preconditions", 5000);
  required(v.steps, errors, "steps", "Steps");
  required(v.expected_result, errors, "expected_result", "Expected result");
  return errors;
}

export function validateExecution(v: { environment: string; build_version: string; notes: string }): Errors {
  const errors: Errors = {};
  maxLen(v.environment, errors, "environment", "Environment", 100, true);
  maxLen(v.build_version, errors, "build_version", "Build version", 100, true);
  maxLen(v.notes, errors, "notes", "Notes", 5000);
  return errors;
}

export function validateDefect(v: {
  title: string;
  description: string;
  execution_id: string;
  assigned_to: string;
}): Errors {
  const errors: Errors = {};
  title(v.title, errors);
  maxLen(v.description, errors, "description", "Description", 5000);
  if (parseOptionalId(v.execution_id) === undefined) errors.execution_id = "Execution ID must be a positive whole number.";
  if (parseOptionalId(v.assigned_to) === undefined) errors.assigned_to = "Assignee ID must be a positive whole number.";
  return errors;
}

export function validateNewUser(v: { username: string; email: string; password: string }): Errors {
  const errors: Errors = {};
  const name = v.username.trim();
  if (name.length < 3 || name.length > 50) errors.username = "Username must be 3–50 characters.";
  else if (!USERNAME.test(name)) errors.username = "Use letters, digits, '.', '_' or '-' only.";
  const mail = v.email.trim();
  if (!mail) errors.email = "Email is required.";
  else if (mail.length > 254 || !EMAIL.test(mail)) errors.email = "Enter a valid email address.";
  Object.assign(errors, validateNewPassword(v.password, "password"));
  return errors;
}

export function hasErrors(errors: Errors): boolean {
  return Object.keys(errors).length > 0;
}
