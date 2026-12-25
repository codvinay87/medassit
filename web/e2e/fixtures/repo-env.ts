import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const REPO_ENV = path.resolve(__dirname, "..", "..", "..", ".env");

/** Load repo-root .env into process.env (does not log values). */
export function hydrateEnvFromRepoRoot(): void {
  if (!fs.existsSync(REPO_ENV)) return;
  const lines = fs.readFileSync(REPO_ENV, "utf8").split(/\r?\n/);
  for (const line of lines) {
    const m = line.match(/^\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (!m) continue;
    const key = m[1];
    const value = m[2].replace(/^['"]|['"]$/g, "").trim();
    if (!value || value === "<PLACEHOLDER>") continue;
    if (process.env[key] === undefined) {
      process.env[key] = value;
    }
  }
}

export function readEnvFileValue(key: string): string | undefined {
  hydrateEnvFromRepoRoot();
  const fromProcess = process.env[key];
  if (fromProcess && fromProcess.length > 0) return fromProcess;
  if (!fs.existsSync(REPO_ENV)) return undefined;
  const lines = fs.readFileSync(REPO_ENV, "utf8").split(/\r?\n/);
  for (const line of lines) {
    const m = line.match(/^\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (m && m[1] === key) {
      const value = m[2].replace(/^['"]|['"]$/g, "").trim();
      if (value && value !== "<PLACEHOLDER>") return value;
    }
  }
  return undefined;
}

const API_CONTAINERS = ["medassistcopy-api-1", "medassist-api-1"];

function internalTokenFromDockerApi(): string | undefined {
  for (const container of API_CONTAINERS) {
    try {
      const token = execSync(`docker exec ${container} printenv INTERNAL_TOKEN`, {
        encoding: "utf8",
        stdio: ["ignore", "pipe", "ignore"],
        timeout: 5000,
      }).trim();
      if (token.length > 0) return token;
    } catch {
      // try next container name
    }
  }
  return undefined;
}

let cachedWebhookToken: string | undefined;

export function internalTokenForWebhooks(): string {
  if (cachedWebhookToken) return cachedWebhookToken;
  cachedWebhookToken =
    readEnvFileValue("INTERNAL_TOKEN") ||
    process.env.INTERNAL_TOKEN ||
    internalTokenFromDockerApi() ||
    "local-dev-internal-token-change-me";
  return cachedWebhookToken;
}