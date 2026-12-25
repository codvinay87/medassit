import { getAccessToken, getRefreshToken } from "@/lib/session";
import { getApiBase } from "@/lib/api/client";

type BearerStreamInit = {
  method?: string;
  body?: string;
};

async function consumeSseBody(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: string, data: string) => void,
): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let eventName = "message";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const lines = buf.split("\n");
    buf = lines.pop() || "";
    for (const line of lines) {
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      else if (line.startsWith("data:")) {
        onEvent(eventName, line.slice(5).trim());
        eventName = "message";
      }
    }
  }
}

/** fetch streaming with Bearer (R-136) — not EventSource. */
export async function openBearerStream(
  path: string,
  onEvent: (event: string, data: string) => void,
  signal?: AbortSignal,
  extraHeaders?: Record<string, string>,
  init?: BearerStreamInit,
): Promise<void> {
  const token = getAccessToken();
  if (!token) throw new Error("Not signed in");

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    Accept: "text/event-stream",
    ...extraHeaders,
  };
  if (init?.body) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${getApiBase()}${path}`, {
    method: init?.method ?? "GET",
    headers,
    body: init?.body,
    signal,
  });
  if (res.status === 401 && getRefreshToken()) {
    throw new Error("Session expired");
  }
  if (!res.ok || !res.body) {
    throw new Error(`Stream failed (${res.status})`);
  }
  await consumeSseBody(res.body, onEvent);
}