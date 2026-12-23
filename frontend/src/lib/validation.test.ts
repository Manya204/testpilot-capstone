import {
  hasErrors,
  parseOptionalId,
  positiveInt,
  validateChangePassword,
  validateDefect,
  validateExecution,
  validateLogin,
  validateNewUser,
  validateRequirement,
  validateTestCase,
} from "./validation";

describe("validation (mirrors backend limits)", () => {
  it("requires login username and password", () => {
    expect(validateLogin("", "")).toEqual({ username: "Username is required.", password: "Password is required." });
    expect(hasErrors(validateLogin("tester1", "x"))).toBe(false);
  });

  it("enforces title boundaries 1..200 after trimming", () => {
    expect(validateRequirement({ title: "   ", description: "" }).title).toBeDefined();
    expect(validateRequirement({ title: "a".repeat(200), description: "" }).title).toBeUndefined();
    expect(validateRequirement({ title: "a".repeat(201), description: "" }).title).toBeDefined();
  });

  it("enforces description limit of 5000", () => {
    expect(validateRequirement({ title: "ok", description: "a".repeat(5000) }).description).toBeUndefined();
    expect(validateRequirement({ title: "ok", description: "a".repeat(5001) }).description).toBeDefined();
  });

  it("measures long text as-is but strips short text, like the backend", () => {
    // LongText (description/notes) is not stripped server-side: trailing whitespace counts.
    expect(validateRequirement({ title: "ok", description: "a".repeat(5000) + " " }).description).toBeDefined();
    expect(validateExecution({ environment: "", build_version: "", notes: "n".repeat(5000) + " " }).notes).toBeDefined();
    // ShortText (environment/build) is stripped server-side: surrounding whitespace does not count.
    expect(validateExecution({ environment: "  " + "e".repeat(100) + "  ", build_version: "", notes: "" })).toEqual({});
  });

  it("requires steps and expected result for test cases", () => {
    const errors = validateTestCase({ title: "t", preconditions: "", steps: " ", expected_result: "" });
    expect(Object.keys(errors).sort()).toEqual(["expected_result", "steps"]);
  });

  it("limits execution environment and build version to 100 characters", () => {
    expect(validateExecution({ environment: "e".repeat(100), build_version: "", notes: "" })).toEqual({});
    const errors = validateExecution({ environment: "e".repeat(101), build_version: "b".repeat(101), notes: "" });
    expect(Object.keys(errors).sort()).toEqual(["build_version", "environment"]);
  });

  it("parses optional ids", () => {
    expect(parseOptionalId("")).toBeNull();
    expect(parseOptionalId(" 7 ")).toBe(7);
    expect(parseOptionalId("0")).toBeUndefined();
    expect(parseOptionalId("-3")).toBeUndefined();
    expect(parseOptionalId("1.5")).toBeUndefined();
    expect(parseOptionalId("abc")).toBeUndefined();
  });

  it("validates defect id fields", () => {
    const errors = validateDefect({ title: "t", description: "", execution_id: "x", assigned_to: "0" });
    expect(Object.keys(errors).sort()).toEqual(["assigned_to", "execution_id"]);
  });

  it("validates new user fields and password length boundary of 12", () => {
    const bad = validateNewUser({ username: "a!", email: "nope", password: "a".repeat(11) });
    expect(Object.keys(bad).sort()).toEqual(["email", "password", "username"]);
    expect(hasErrors(validateNewUser({ username: "new.user_1", email: "u@example.test", password: "a".repeat(12) }))).toBe(false);
    expect(validateNewUser({ username: "abc", email: "u@example.test", password: "a".repeat(129) }).password).toBeDefined();
  });

  it("checks password confirmation", () => {
    expect(validateChangePassword("", "short", "short")).toMatchObject({ current_password: expect.any(String), new_password: expect.any(String) });
    expect(validateChangePassword("old", "a".repeat(12), "b".repeat(12)).confirm).toBe("Passwords do not match.");
    expect(validateChangePassword("old", "a".repeat(12), "a".repeat(12))).toEqual({});
  });
});

describe("positiveInt (filter input)", () => {
  it.each([
    ["4", 4],
    [" 12 ", 12],
    ["", ""],
    ["abc", ""],
    ["0", ""],
    ["-3", ""],
    ["1.5", ""],
  ])("maps %j to %j", (input, expected) => {
    expect(positiveInt(input)).toBe(expected);
  });
});
