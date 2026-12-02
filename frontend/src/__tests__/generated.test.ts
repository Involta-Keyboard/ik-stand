/**
 * GENERATED — G4: the generated nav files are exactly what the scaffold
 * wrote (stapel.composition.json `navigation.resolved.generated`, SHA-256).
 * A hand edit fails here: change the composition (stapel.composition.json,
 * stapel.app-nav.json) and run `stapel-nav-regenerate` instead.
 */
import { describe, expect, it } from "vitest";
import composition from "../../stapel.composition.json";

const files = import.meta.glob(["../**/*.ts", "../**/*.tsx"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

const recorded: Record<string, string> = composition.navigation.resolved.generated;
const PREFIX = "frontend/";

async function sha256(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

describe("generated files", () => {
  it("are byte-identical to what the scaffold recorded", async () => {
    const drift: string[] = [];
    for (const [path, hash] of Object.entries(recorded)) {
      const text = files[`../${path.slice(PREFIX.length).replace(/^src\//, "")}`];
      if (text === undefined || (await sha256(text)) !== hash) drift.push(path);
    }
    expect(drift).toEqual([]);
  });
});
