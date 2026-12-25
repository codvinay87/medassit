"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { formatRelativeAgo } from "@/lib/format";

type StoreOrder = {
  order_id: string;
  order_no: string;
  status: string;
  customer_name: string;
  has_life_saving: boolean;
  item_count: number;
  store_code: string;
  placed_at: string | null;
};

type Column = {
  key: string;
  title: string;
  /** Order statuses shown in this column. The "Packing" column has no backend status. */
  statuses: string[];
};

const COLUMNS: Column[] = [
  { key: "new", title: "New", statuses: ["placed"] },
  { key: "packing", title: "Packing", statuses: [] },
  { key: "ready", title: "Ready for rider", statuses: ["packed"] },
  { key: "handed", title: "Handed over", statuses: ["out_for_delivery"] },
];

/** Life-saving first, then newest first. */
function sortCards(a: StoreOrder, b: StoreOrder): number {
  if (a.has_life_saving !== b.has_life_saving) return a.has_life_saving ? -1 : 1;
  return (b.placed_at ?? "").localeCompare(a.placed_at ?? "");
}

/** Design 8.9: four-column board for the store operator. */
export default function StorePage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["store-orders"],
    queryFn: () => apiFetch<{ orders: StoreOrder[] }>("/api/v1/store/orders"),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["store-orders"] });
    setLastUpdated(new Date());
  }, [qc]);

  async function setStatus(orderId: string, status: "packed" | "handed_to_rider") {
    setMsg(null);
    setBusyId(orderId);
    try {
      await apiFetch(`/api/v1/store/orders/${orderId}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Update failed");
    } finally {
      setBusyId(null);
    }
  }

  const orders = q.data?.orders ?? [];
  const storeCode = orders[0]?.store_code ?? "";
  const priorityCount = orders.filter((o) => o.has_life_saving).length;

  return (
    <AppShell title="Store orders" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message}>
        <div className="flex flex-col gap-4 bg-slate-50 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <span data-testid="store-code" className="font-mono text-2xl font-semibold text-on-surface">
              {storeCode || "No store orders"}
            </span>
            <span
              data-testid="store-open-chip"
              className="rounded-full bg-surface-container px-3 py-1 text-sm font-medium tabular-nums"
            >
              Open: {orders.length} orders
            </span>
            <span
              data-testid="store-priority-chip"
              className="rounded-full bg-red-100 px-3 py-1 text-sm font-medium tabular-nums text-red-900"
            >
              Priority: {priorityCount}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            {COLUMNS.map((col) => {
              const cards = orders.filter((o) => col.statuses.includes(o.status)).sort(sortCards);
              return (
                <section
                  key={col.key}
                  aria-label={col.title}
                  data-testid={`store-col-${col.key}`}
                  className="flex flex-col gap-3 rounded-md bg-surface-container p-3"
                >
                  <div className="flex items-center justify-between">
                    <h2 className="text-lg font-semibold text-on-surface">{col.title}</h2>
                    <span
                      data-testid={`store-count-${col.key}`}
                      className="rounded-full bg-white px-3 py-1 text-sm font-medium tabular-nums"
                    >
                      {cards.length}
                    </span>
                  </div>
                  {cards.map((o) => (
                    <article
                      key={o.order_id}
                      data-testid={`store-card-${o.order_no}`}
                      data-priority={String(o.has_life_saving)}
                      className={
                        o.has_life_saving
                          ? "flex flex-col gap-2 rounded-md border-2 border-error bg-white p-3"
                          : "flex flex-col gap-2 rounded-md border border-slate-300 bg-white p-3"
                      }
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-sm text-on-surface">{o.order_no}</span>
                        {o.has_life_saving ? (
                          <span className="rounded-full bg-error px-3 py-1 text-sm font-medium text-white">
                            Life-saving – pack first
                          </span>
                        ) : col.key === "handed" ? (
                          <span className="rounded-full bg-green-100 px-3 py-1 text-sm font-medium text-green-900">
                            Handed over
                          </span>
                        ) : (
                          <span className="rounded-full bg-surface-container px-3 py-1 text-sm font-medium text-on-surface">
                            Standard
                          </span>
                        )}
                      </div>
                      <p className="text-sm tabular-nums text-on-surface-variant">
                        {o.item_count} items
                        {o.placed_at ? ` • ${formatRelativeAgo(o.placed_at)}` : ""}
                      </p>
                      {col.key === "new" ? (
                        <button
                          type="button"
                          data-testid="store-action-btn"
                          disabled={busyId === o.order_id}
                          onClick={() => void setStatus(o.order_id, "packed")}
                          className="min-h-touch w-full rounded-md bg-primary px-3 font-medium text-white disabled:opacity-60"
                        >
                          Mark packed
                        </button>
                      ) : null}
                      {col.key === "ready" ? (
                        <button
                          type="button"
                          data-testid="store-action-btn"
                          disabled={busyId === o.order_id}
                          onClick={() => void setStatus(o.order_id, "handed_to_rider")}
                          className="min-h-touch w-full rounded-md bg-primary px-3 font-medium text-white disabled:opacity-60"
                        >
                          Mark Handed over
                        </button>
                      ) : null}
                    </article>
                  ))}
                </section>
              );
            })}
          </div>
          {msg ? (
            <p role="alert" data-testid="store-msg" className="text-sm text-error">
              {msg}
            </p>
          ) : null}
        </div>
      </StatePanel>
    </AppShell>
  );
}
