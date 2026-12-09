// A screen is marked built in roles.ts exactly when its page exists, so navigation never links a
// missing page and a new page is never left out of navigation (SPEC_DECISIONS 76).
import { existsSync } from "node:fs";
import { readdir } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { SCREENS } from "@/config/roles";

const BANK_APP = path.resolve(__dirname, "..", "src", "app", "(bank)");

describe("built screens", () => {
  it("have a page, and unbuilt ones have none", () => {
    for (const screen of Object.values(SCREENS)) {
      const page = path.join(BANK_APP, screen.href, "page.tsx");
      expect(existsSync(page), `${screen.href} built=${screen.built}`).toBe(screen.built);
    }
  });

  it("cover every page of the signed-in area but the home page", async () => {
    const entries = await readdir(BANK_APP, { recursive: true, withFileTypes: true });
    const hrefs = entries
      .filter((entry) => entry.isFile() && entry.name === "page.tsx")
      .map((entry) => "/" + path.relative(BANK_APP, entry.parentPath).split(path.sep).join("/"))
      .filter((href) => href !== "/");
    const built = Object.values(SCREENS)
      .filter((screen) => screen.built)
      .map((screen) => screen.href);
    for (const href of hrefs)
      expect(
        built.some((b) => href.startsWith(b)),
        href,
      ).toBe(true);
  });
});
