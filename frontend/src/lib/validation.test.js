import assert from "node:assert/strict";
import test from "node:test";
import { validateName } from "./validation.js";

test("accepts valid names across languages, accents, spaces, hyphens, and apostrophes", () => {
  const validCases = [
    ["John Doe", "John Doe"],
    ["Anne-Marie", "Anne-Marie"],
    ["O'Connor", "O'Connor"],
    ["O’Connor", "O’Connor"],
    ["José García", "José García"],
    ["François Müller", "François Müller"],
    ["e\u0301lève", "e\u0301lève"],
    ["李明", "李明"],
    ["محمد", "محمد"],
    ["अमित शर्मा", "अमित शर्मा"],
    ["  Anne-Marie  ", "Anne-Marie"],
  ];

  for (const [input, expectedValue] of validCases) {
    const result = validateName(input);
    assert.equal(result.valid, true, `Expected "${input}" to be valid`);
    assert.equal(result.value, expectedValue);
    assert.equal(result.error, "");
  }
});

test("rejects digit-only and mixed-digit names with the numbers error", () => {
  for (const input of ["123", "John123", "  123  ", "A1"]) {
    const result = validateName(input);
    assert.equal(result.valid, false, `Expected "${input}" to be rejected`);
    assert.equal(result.error, "Name can't contain numbers.");
  }
});

test("rejects blank and whitespace-only names", () => {
  for (const input of ["", "   ", "\t\n"]) {
    const result = validateName(input);
    assert.equal(result.valid, false);
    assert.equal(result.error, "Full name is required.");
  }
});

test("rejects punctuation-only names", () => {
  for (const input of ["-", "---", "'", "’", "- '", "  ---  "]) {
    const result = validateName(input);
    assert.equal(result.valid, false, `Expected "${input}" to be rejected`);
    assert.equal(result.error, "Name must contain at least one letter.");
  }
});

test("rejects names with disallowed special characters", () => {
  for (const input of ["John@Doe", "Jane_Doe", "Alice!", "Bob.Smith"]) {
    const result = validateName(input);
    assert.equal(result.valid, false, `Expected "${input}" to be rejected`);
    assert.equal(
      result.error,
      "Name can only contain letters, spaces, hyphens, and apostrophes."
    );
  }
});
