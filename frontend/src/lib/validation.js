const ALLOWED_NAME_CHARS_REGEX = /^[\p{L}\p{M} '\-\u2010\u2019]+$/u;
const HAS_DIGIT_REGEX = /\p{Nd}/u;
const HAS_LETTER_REGEX = /\p{L}/u;

export const MAX_NAME_LENGTH = 200;

/**
 * Trim and validate a registration full name.
 * Returns an object with `{ valid, value, error }`.
 */
export function validateName(rawName) {
  const trimmed = typeof rawName === "string" ? rawName.trim() : "";

  if (!trimmed) {
    return { valid: false, value: "", error: "Full name is required." };
  }

  if (trimmed.length > MAX_NAME_LENGTH) {
    return {
      valid: false,
      value: trimmed,
      error: `Full name must be ${MAX_NAME_LENGTH} characters or fewer.`,
    };
  }

  if (HAS_DIGIT_REGEX.test(trimmed)) {
    return { valid: false, value: trimmed, error: "Name can't contain numbers." };
  }

  if (!ALLOWED_NAME_CHARS_REGEX.test(trimmed)) {
    return {
      valid: false,
      value: trimmed,
      error: "Name can only contain letters, spaces, hyphens, and apostrophes.",
    };
  }

  if (!HAS_LETTER_REGEX.test(trimmed)) {
    return {
      valid: false,
      value: trimmed,
      error: "Name must contain at least one letter.",
    };
  }

  return { valid: true, value: trimmed, error: "" };
}
