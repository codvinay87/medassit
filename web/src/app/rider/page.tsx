"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { apiFetch } from "@/lib/api/client";

export default function RiderPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["deliveries"],
    queryFn: () =>
      apiFetch<{
        deliveries: Array<{
          delivery_id: string;
          status: string;
          order_no: string;
        }>;
      }>("/api/v1/deliveries?mine=true"),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["deliveries"] });
    setLastUpdated(new Date());
  }, [qc]);

  async function setStatus(deliveryId: string, status: "picked_up" | "delivered") {
    setMsg(null);
    try {
      await apiFetch(`/api/v1/deliveries/${deliveryId}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      await refresh();
      setMsg(`Marked ${status}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Update failed");
    }
  }

  const list = q.data?.deliveries ?? [];

  return (
    <AppShell title="My deliveries" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message} empty={list.length === 0}>
        <ul className="space-y-3 p-4">
          {list.map((d) => (
            <li key={d.delivery_id} className="rounded border bg-white p-3">
              <p className="font-mono font-semibold">{d.order_no}</p>
              <StatusPill tone="slate" label={d.status} />
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  className="min-h-touch rounded border px-3 text-sm"
                  onClick={() => void setStatus(d.delivery_id, "picked_up")}
                >
                  Picked up
                </button>
                <button
                  type="button"
                  className="min-h-touch rounded bg-primary px-3 text-sm text-white"
                  onClick={() => void setStatus(d.delivery_id, "delivered")}
                >
                  Delivered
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