// Lighthouse CI loads this file as CommonJS.
// eslint-disable-next-line @typescript-eslint/no-require-imports
const { readFileSync } = require("node:fs");

const ORIGIN = process.env.LIGHTHOUSE_ORIGIN ?? "http://localhost:3100";

module.exports = {
  ci: {
    collect: {
      url: [`${ORIGIN}/`, `${ORIGIN}/check-in`, `${ORIGIN}/check-in/results`],
      numberOfRuns: 3,
      // The check-in and result pages need the session that prepare-session.mjs saved.
      settings: { extraHeaders: JSON.parse(readFileSync(".lighthouseci/cookie.json", "utf8")) },
    },
    assert: {
      assertions: {
        "categories:accessibility": ["error", { minScore: 0.95 }],
        "categories:performance": ["error", { minScore: 0.85 }],
      },
    },
  },
};
