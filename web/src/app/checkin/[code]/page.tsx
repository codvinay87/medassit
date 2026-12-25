"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { DEMO_DISCLAIMER } from "@/lib/routes";

/** R-132: buttons 1 / 2 / 3 only on web */
export default function CheckinPage() {
  const params = useParams();
  const code = String(params.code ?? "");
  const [info, setInfo] = useState<{ id: string; status: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  async function lookup() {
    setLoading(true);
    setError(null);
    try {
      const row = await apiFetch<{ id: string; status: string }>(`/api/v1/checkins/by-code/${encodeURIComponent(code)}`);
      setInfo(row);
    } catch (e) {
      setInfo(null);
      setError(e instanceof Error ? e.message : "Check-in not found");
    } finally {
      setLoading(false);
    }
  }

  async function reply(choice: string) {
    if (!info) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ outcome: string }>(`/api/v1/checkins/${info.id}/reply`, {
        method: "POST",
        body: JSON.stringify({ choice }),
      });
      setResult(res.outcome || "saved");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save reply");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell title={`Check-in ${code}`}>
      <div className="mx-auto max-w-md space-y-4 p-4">
        <p className="text-sm text-on-surface-variant">{DEMO_DISCLAIMER}</p>
        <StatePanel loading={loading && !info} error={error}>
          {!info ? (
            <button type="button" className="min-h-touch w-full rounded-md bg-primary text-white" onClick={() => void lookup()}>
              Load my check-in
            </button>
          ) : (
            <>
              <p className="text-sm">Status: {info.status}</p>
              <div className="grid gap-2">
                <button type="button" data-testid="checkin-1" className="min-h-touch rounded-md bg-success text-white" onClick={() => void reply("1")}>
                  1 — I feel fine
                </button>
                <button type="button" data-testid="checkin-2" className="min-h-touch rounded-md bg-warning text-white" onClick={() => void reply("2")}>
                  2 — Talk to support
                </button>
                <button type="button" data-testid="checkin-3" className="min-h-touch rounded-md bg-error text-white" onClick={() => void reply("3")}>
                  3 — Need ambulance
                </button>
              </div>
            </>
          )}
          {result ? <p className="text-sm text-success">Thank you — recorded as {result}</p> : null}
        </StatePanel>
      </div>
    </AppShell>
  );
}