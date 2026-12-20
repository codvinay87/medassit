"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { formatIst } from "@/lib/format";

export default function OrdersPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const q = useQuery({
    queryKey: ["my-orders"],
    queryFn: () => apiFetch<{ orders: Array<{ order_no: string; status: string; placed_at: string | null }> }>("/api/v1/me/orders"),
  });
  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["my-orders"] });
    setLastUpdated(new Date());
  }, [qc]);

  const orders = q.data?.orders ?? [];
  return (
    <AppShell title="My orders" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message} empty={orders.length === 0} emptyMessage="No orders yet">
        <ul className="divide-y divide-slate-200">
          {orders.map((o) => (
            <li key={o.order_no} className="px-4 py-3">
              <p className="font-mono font-semibold">{o.order_no}</p>
              <p className="text-sm text-on-surface-variant">
                {o.status}
                {o.placed_at ? ` · ${formatIst(o.placed_at)}` : ""}
              </p>
            </li>
          ))}
        </ul>
      </StatePanel>
    </AppShell>
  );
}