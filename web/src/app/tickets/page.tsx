"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { apiFetch } from "@/lib/api/client";

export default function TicketsPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const q = useQuery({
    queryKey: ["tickets"],
    queryFn: () => apiFetch<{ items: Array<{ id: string; ticket_no: string; status: string }> }>("/api/v1/tickets"),
  });
  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["tickets"] });
    setLastUpdated(new Date());
  }, [qc]);

  const tickets = q.data?.items ?? [];
  return (
    <AppShell title="Tickets" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message} empty={tickets.length === 0}>
        <ul className="divide-y">
          {tickets.map((t) => (
            <li key={t.id} className="flex items-center justify-between px-4 py-3">
              <Link href={`/tickets/${t.id}`} className="font-mono font-medium text-primary">
                {t.ticket_no}
              </Link>
              <StatusPill tone="slate" label={t.status.replaceAll("_", " ")} />
            </li>
          ))}
        </ul>
      </StatePanel>
    </AppShell>
  );
}