import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

describe("globals.css", () => {
  it("[MA-009][AC-1] font @import is the first statement, before every @tailwind", () => {
    const raw = fs.readFileSync(path.resolve(__dirname, "globals.css"), "utf8");
    const css = raw.replace(/\/\*[\s\S]*?\*\//g, "").trim();

    expect(css.startsWith("@import url(")).toBe(true);
    const firstStatement = css.slice(0, css.indexOf(");") + 2);
    expect(firstStatement).toContain("https://fonts.googleapis.com/css2?");
    expect(firstStatement).toContain("family=Inter");
    expect(firstStatement).toContain("family=JetBrains+Mono");

    const importIdx = css.indexOf("@import");
    const tailwindIdxs = [...css.matchAll(/@tailwind\b/g)].map((m) => m.index as number);
    expect(tailwindIdxs.length).toBeGreaterThan(0);
    for (const idx of tailwindIdxs) expect(importIdx).toBeLessThan(idx);
  });
});
