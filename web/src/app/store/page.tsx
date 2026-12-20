"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { apiFetch } from "@/lib/api/client";

export default function StorePage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["store-orders"],
    queryFn: () =>
      apiFetch<{ orders: Array<{ order_id: string; order_no: string; status: string }> }>(
        "/api/v1/store/orders",
      ),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["store-orders"] });
    setLastUpdated(new Date());
  }, [qc]);

  async function setStatus(orderId: string, status: "packed" | "handed_to_rider") {
    setMsg(null);
    try {
      await apiFetch(`/api/v1/store/orders/${orderId}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      await refresh();
      setMsg(`Order ${status.replaceAll("_", " ")}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Update failed");
    }
  }

  const orders = q.data?.orders ?? [];

  return (
    <AppShell title="Store orders" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message} empty={orders.length === 0}>
        <ul className="space-y-3 p-4">
          {orders.map((o) => (
            <li key={o.order_id} className="rounded border bg-white p-3">
              <p className="font-mono font-semibold">{o.order_no}</p>
              <StatusPill tone="amber" label={o.status} />
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  className="min-h-touch rounded border px-3 text-sm"
                  onClick={() => void setStatus(o.order_id, "packed")}
                >
                  Packed
                </button>
                <button
                  type="button"
                  className="min-h-touch rounded bg-primary px-3 text-sm text-white"
                  onClick={() => void setStatus(o.order_id, "handed_to_rider")}
                >
                  Hand to rider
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