"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { apiFetch } from "@/lib/api/client";
import { openBearerStream } from "@/lib/api/sse";
import { formatIst } from "@/lib/format";

type AlertRow = {
  order_id: string;
  order_no: string;
  alert_status: string;
  delivery_status: string;
  placed_at: string;
  customer: { name: string; phone_e164: string; address: string };
  medicines: Array<{ name: string; qty: number }>;
};

export default function AlertsPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const q = useQuery({
    queryKey: ["alerts"],
    queryFn: () => apiFetch<{ items: AlertRow[] }>("/api/v1/alerts?status=NEW,CALL_NOW"),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["alerts"] });
    setLastUpdated(new Date());
  }, [qc]);

  useEffect(() => {
    const ac = new AbortController();
    let lastEventId: string | undefined;
    let backoffMs = 1000;

    const run = async () => {
      while (!ac.signal.aborted) {
        try {
          await openBearerStream(
            "/api/v1/stream/alerts",
            (eventType, data) => {
              if (eventType.startsWith("alert") || eventType.startsWith("ticket")) {
                void refresh();
              }
              try {
                const parsed = JSON.parse(data) as { id?: number };
                if (parsed.id != null) lastEventId = String(parsed.id);
              } catch {
                /* ignore */
              }
            },
            ac.signal,
            lastEventId ? { "Last-Event-ID": lastEventId } : undefined,
          );
          backoffMs = 1000;
        } catch {
          if (ac.signal.aborted) break;
          await new Promise((r) => setTimeout(r, backoffMs));
          backoffMs = Math.min(backoffMs * 2, 30_000);
        }
      }
    };
    void run();
    return () => ac.abort();
  }, [refresh]);

  const alerts = q.data?.items ?? [];

  return (
    <AppShell title="Live alerts" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message} empty={alerts.length === 0} emptyMessage="No open alerts">
        <ul className="space-y-3 p-4">
          {alerts.map((a) => (
            <li key={a.order_id} className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono font-semibold" data-testid={`alert-order-${a.order_no}`}>
                  {a.order_no}
                </span>
                <StatusPill
                  tone={a.alert_status === "CALL_NOW" ? "red" : "amber"}
                  label={a.alert_status === "CALL_NOW" ? "Call now" : "New alert"}
                />
              </div>
              <p className="mt-2 text-sm">{a.customer.name}</p>
              <p className="text-sm text-on-surface-variant">{a.customer.phone_e164}</p>
              <p className="text-sm">{a.customer.address}</p>
              <p className="text-sm text-on-surface-variant">
                {a.medicines.map((m) => `${m.name} ×${m.qty}`).join(", ")}
              </p>
              <p className="text-xs text-on-surface-variant">
                Placed {formatIst(a.placed_at)} · {a.delivery_status}
              </p>
              <Link href={`/calls/${a.order_id}`} className="mt-3 inline-block text-primary underline">
                Open call screen
              </Link>
            </li>
          ))}
        </ul>
      </StatePanel>
      <nav className="border-t px-4 py-2 text-sm">
        <Link href="/tickets" className="text-primary underline">
          Tickets
        </Link>
      </nav>
    </AppShell>
  );
}