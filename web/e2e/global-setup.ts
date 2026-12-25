import { execSync } from "node:child_process";
import path from "node:path";
import { hydrateEnvFromRepoRoot } from "./fixtures/repo-env";

const WALLET_SQL =
  "UPDATE wallets SET balance_paise = 1000000 WHERE user_id = (SELECT id FROM users WHERE email = 'customer1@no-email.invalid');";

const DB_CONTAINERS = ["medassist-db-1", "medassistcopy-db-1"];
const API_CONTAINERS = ["medassist-api-1", "medassistcopy-api-1"];
const OLLAMA_CONTAINERS = ["medassistcopy-ollama-1", "medassist-ollama-1"];

const REPO_ROOT = path.resolve(__dirname, "..", "..");
const CORPUS_HOST_DIR = path.join(REPO_ROOT, "scripts", "docs_corpus");

const INGEST_PYTHON =
  "from pathlib import Path; from app.db import SessionLocal; from app.rag.ingest import ingest_corpus; " +
  "db = SessionLocal(); " +
  "try: print(ingest_corpus(db, Path('/tmp/docs_corpus'))); " +
  "finally: db.close()";

function runOnFirstDockerContainer(
  containers: string[],
  command: string,
  options?: { timeoutMs?: number; env?: Record<string, string> },
): boolean {
  const timeout = options?.timeoutMs ?? 30_000;
  const envFlags = options?.env
    ? Object.entries(options.env)
        .map(([k, v]) => `-e ${k}=${v}`)
        .join(" ")
    : "";
  for (const container of containers) {
    try {
      execSync(`docker exec ${envFlags} ${container} ${command}`, {
        stdio: "ignore",
        timeout,
      });
      return true;
    } catch {
      // Try next container name.
    }
  }
  return false;
}

/** Copy docs corpus into API container and run idempotent ingest (MA-003 symptom stream). */
function ingestDocChunksOnFirstApiContainer(): void {
  const ingestTimeoutMs = 180_000;
  for (const container of API_CONTAINERS) {
    try {
      execSync(
        `docker cp ${JSON.stringify(CORPUS_HOST_DIR)} ${container}:/tmp/docs_corpus`,
        { stdio: "ignore", timeout: 60_000 },
      );
      execSync(
        `docker exec -e EMBEDDING_PROVIDER=ollama -e CHAT_PROVIDER=ollama ${container} uv run python -c ${JSON.stringify(INGEST_PYTHON)}`,
        { stdio: "ignore", timeout: ingestTimeoutMs },
      );
      return;
    } catch {
      // Try next container name.
    }
  }
}

/** Keeps insulin E2E green when prior runs drained the demo wallet. */
export default function globalSetup() {
  hydrateEnvFromRepoRoot();
  runOnFirstDockerContainer(
    DB_CONTAINERS,
    `psql -U medassist -d medassist -c "${WALLET_SQL}"`,
  );

  // MA-003 symptom stream needs embedded doc chunks (idempotent when already ingested).
  ingestDocChunksOnFirstApiContainer();
  // MA-003 AC-3 / MA-005 AC-8: first Ollama generate can exceed Playwright's 180s window.
  runOnFirstDockerContainer(OLLAMA_CONTAINERS, `ollama run llama3.2 "ready"`, {
    timeoutMs: 120_000,
  });
  // Laptop without Docker: run `make ingest` manually before MA-003 E2E.
}