// Your JavaScript code can go here.
// Helpers shared by the calculation pages (loaded in layout.html).

const OPERATION_TYPES = ['addition', 'subtraction', 'multiplication', 'division'];

/**
 * Validate a calculation before it is sent to the API.
 *
 * Every comma-separated entry must be a number. Number() is used instead of
 * parseFloat() because parseFloat('5abc') returns 5 and would hide the typo.
 *
 * Returns { inputs, error }, where error is null if the calculation is valid.
 */
function validateCalculation(type, inputsText) {
  const invalid = (error) => ({ inputs: [], error });

  if (!OPERATION_TYPES.includes(type)) {
    return invalid('Please choose a valid operation type.');
  }

  const entries = inputsText.split(',').map((entry) => entry.trim());
  if (entries.filter((entry) => entry !== '').length < 2) {
    return invalid('Please enter at least two numbers, separated by commas.');
  }

  const inputs = [];
  for (const entry of entries) {
    if (entry === '') {
      return invalid('Please remove the extra comma.');
    }
    const number = Number(entry);
    if (!Number.isFinite(number)) {
      return invalid(`"${entry}" is not a valid number.`);
    }
    inputs.push(number);
  }

  if (type === 'division' && inputs.slice(1).includes(0)) {
    return invalid('Cannot divide by zero.');
  }

  return { inputs, error: null };
}

/**
 * Get a readable message from an API error response.
 *
 * FastAPI sends `detail` as a string for errors raised in the routes, but as a
 * list of objects when Pydantic rejects the request.
 */
function apiErrorMessage(data, fallback) {
  if (Array.isArray(data.detail)) {
    return data.detail.map((e) => e.msg.replace('Value error, ', '')).join('. ');
  }
  return data.detail || fallback;
}

/**
 * Parse an API timestamp. They are in UTC but have no timezone suffix, so
 * without the 'Z' the browser would read them as local time.
 */
function parseUtcDate(value) {
  return new Date(/(Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
}