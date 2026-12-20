export type ApiErrorBody = {
  error: {
    code: string;
    message: string;
    request_id?: string;
  };
};

export function parseApiError(res: unknown, fallback: string): string {
  if (res && typeof res === "object" && "error" in res) {
    const e = (res as ApiErrorBody).error;
    const id = e.request_id ? ` (ref ${e.request_id})` : "";
    return `${e.message || fallback}${id}`;
  }
  return fallback;
}