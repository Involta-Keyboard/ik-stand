// GENERATED — the frontend guardrails (@stapel/eslint-plugin) plus the
// TypeScript parser they need. Every stapel rule runs at ERROR: the strict
// preset, then any stapel rule still at "warn" (or in no preset) is raised.
// Project-specific rules belong in an entry you add at the end.
import js from "@eslint/js";
import tseslint from "typescript-eslint";
import stapel from "@stapel/eslint-plugin";

const SOURCE = ["**/*.{ts,tsx,js,jsx,mjs}"];

function raiseToError(value) {
  if (value === "warn" || value === 1) return "error";
  if (Array.isArray(value) && (value[0] === "warn" || value[0] === 1)) {
    return ["error", ...value.slice(1)];
  }
  return value;
}

const strict = stapel.configs.strict.map((block) =>
  block.rules === undefined
    ? block
    : {
        ...block,
        rules: Object.fromEntries(
          Object.entries(block.rules).map(([name, value]) => [
            name,
            name.startsWith("stapel/") ? raiseToError(value) : value,
          ])
        ),
      }
);

const configured = new Set(strict.flatMap((block) => Object.keys(block.rules ?? {})));
const unconfigured = Object.keys(stapel.rules)
  .map((name) => `stapel/${name}`)
  .filter((name) => !configured.has(name));

export default tseslint.config(
  // JSON is ignored: the preset's raw-token carve-out globs pull
  // `*.theme.json` into the lint set; generated files are gated by their own
  // --check.
  {
    ignores: ["dist/**", "node_modules/**", "src/stapel-tokens/**", "**/*.json"],
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...strict,
  {
    files: SOURCE,
    rules: Object.fromEntries(unconfigured.map((name) => [name, "error"])),
  },
  {
    settings: {
      stapel: {
        reservedPathsFile: "../reserved-paths.json",
      },
    },
  },
);
