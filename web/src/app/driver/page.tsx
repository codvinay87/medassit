"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { apiFetch } from "@/lib/api/client";

export default function DriverPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["ambulance"],
    queryFn: () =>
      apiFetch<{
        items: Array<{ id: string; status: string; ticket_no: string }>;
      }>("/api/v1/ambulance-requests?mine=true"),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["ambulance"] });
    setLastUpdated(new Date());
  }, [qc]);

  async function setStatus(id: string, status: string) {
    setMsg(null);
    try {
      await apiFetch(`/api/v1/ambulance-requests/${id}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      await refresh();
      setMsg(`Status ${status}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Update failed");
    }
  }

  const list = q.data?.items ?? [];

  return (
    <AppShell title="Ambulance session" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message} empty={list.length === 0}>
        <ul className="space-y-3 p-4">
          {list.map((r) => (
            <li key={r.id} className="rounded border bg-white p-3">
              <p className="font-mono">{r.ticket_no}</p>
              <StatusPill tone="red" label={r.status} />
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" className="min-h-touch rounded bg-primary px-3 text-white" onClick={() => void setStatus(r.id, "en_route")}>
                  Start session
                </button>
                <button type="button" className="min-h-touch rounded border px-3" onClick={() => void setStatus(r.id, "handed_over")}>
                  Handed over
                </button>
              </div>
            </li>
          ))}
        </ul>
        {msg ? <p className="px-4 text-sm">{msg}</p> : null}
      </StatePanel>
    </AppShell>
  );
}