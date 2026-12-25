import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

/**
 * Login helpers for the six seeded MedAssist roles.
 *
 * Seeded accounts (scripts/seed.py):
 *   customer          customer1@no-email.invalid
 *   medical_support   support@demo
 *   rider             rider1@demo
 *   ambulance_driver  driver1@demo
 *   store_operator    store1@demo
 *   admin             admin@demo
 *
 * The password is NEVER hardcoded here. It is read from process.env.DEMO_SEED_PASSWORD,
 * or, if that is not set, from DEMO_SEED_PASSWORD in the repo-root .env file (gitignored).
 * Use the same value the seed used.
 */

export type Role =
  | "customer"
  | "medical_support"
  | "rider"
  | "ambulance_driver"
  | "store_operator"
  | "admin";

export const SEEDED_ACCOUNTS: Record<Role, { email: string; home: string }> = {
  customer: { email: "customer1@no-email.invalid", home: "/shop" },
  medical_support: { email: "support@demo", home: "/alerts" },
  rider: { email: "rider1@demo", home: "/rider" },
  ambulance_driver: { email: "driver1@demo", home: "/driver" },
  store_operator: { email: "store1@demo", home: "/store" },
  admin: { email: "admin@demo", home: "/admin" },
};

function readEnvFileValue(key: string): string | undefined {
  const candidates = [
    path.resolve(process.cwd(), "..", ".env"), // running from web/
    path.resolve(process.cwd(), ".env"),
  ];
  for (const file of candidates) {
    if (!fs.existsSync(file)) continue;
    const lines = fs.readFileSync(file, "utf8").split(/\r?\n/);
    for (const line of lines) {
      const m = line.match(/^\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
      if (m && m[1] === key) {
        const value = m[2].replace(/^['"]|['"]$/g, "").trim();
        if (value) return value;
      }
    }
  }
  return undefined;
}

export function demoPassword(): string {
  const pw = process.env.DEMO_SEED_PASSWORD || readEnvFileValue("DEMO_SEED_PASSWORD");
  if (!pw) {
    throw new Error(
      "DEMO_SEED_PASSWORD is not set. Export it (same value used by scripts/seed.py) or set it in the repo-root .env before running Playwright.",
    );
  }
  return pw;
}

/**
 * Signs in through /login. Does not assert the landing page, so stories can check it themselves.
 * Note: MedAssist keeps the session in memory only; a full page reload logs the user out.
 * After login, move between pages with in-app links.
 */
export async function loginAs(page: Page, role: Role, emailOverride?: string): Promise<void> {
  const email = emailOverride ?? SEEDED_ACCOUNTS[role].email;
  await page.goto("/login");
  await page.getByTestId("login-email").fill(email);
  await page.getByTestId("login-password").fill(demoPassword());
  await page.getByTestId("login-submit").click();
  await expect(page).not.toHaveURL(/\/login/, { timeout: 15_000 });
}

/** Reads a rupee amount such as "Wallet: ₹1,000" or "₹899" into paise. */
export function rupeesTextToPaise(text: string): number {
  const m = text.replace(/,/g, "").match(/₹\s*(\d+(?:\.\d+)?)/);
  if (!m) throw new Error("No rupee amount found in: " + text);
  return Math.round(Number(m[1]) * 100);
}
