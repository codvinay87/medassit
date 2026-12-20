import { execSync } from "node:child_process";

/** Keeps insulin E2E green when prior runs drained the demo wallet. */
export default function globalSetup() {
  try {
    execSync(
      `docker exec medassist-db-1 psql -U medassist -d medassist -c "UPDATE wallets SET balance_paise = 1000000 WHERE user_id = (SELECT id FROM users WHERE email = 'customer1@no-email.invalid');"`,
      { stdio: "ignore" },
    );
  } catch {
    // Laptop without Docker: ensure seed wallet manually before E2E.
  }
}