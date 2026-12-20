"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";

export default function AdminPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const usersQ = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiFetch<{ users: Array<{ email: string; roles: string[] }> }>("/api/v1/admin/users"),
  });
  const medsQ = useQuery({
    queryKey: ["admin-meds"],
    queryFn: () => apiFetch<{ medicines: Array<{ sku: string; name: string; is_life_saving: boolean }> }>("/api/v1/admin/medicines"),
  });
  const syncQ = useQuery({
    queryKey: ["admin-sync"],
    queryFn: () => apiFetch<{ logs: Array<{ id: string; status: string; source: string }> }>("/api/v1/admin/sync-logs"),
  });

  const refresh = useCallback(async () => {
    await Promise.all([
      qc.refetchQueries({ queryKey: ["admin-users"] }),
      qc.refetchQueries({ queryKey: ["admin-meds"] }),
      qc.refetchQueries({ queryKey: ["admin-sync"] }),
    ]);
    setLastUpdated(new Date());
  }, [qc]);

  const loading = usersQ.isLoading || medsQ.isLoading || syncQ.isLoading;
  const error = usersQ.error?.message || medsQ.error?.message || syncQ.error?.message;

  return (
    <AppShell title="Admin console" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={loading} error={error}>
        <section className="p-4">
          <h2 className="font-semibold">Users</h2>
          <ul className="mt-2 text-sm">
            {(usersQ.data?.users ?? []).slice(0, 8).map((u) => (
              <li key={u.email}>
                {u.email} — {u.roles.join(", ")}
              </li>
            ))}
          </ul>
        </section>
        <section className="border-t p-4">
          <h2 className="font-semibold">Medicines</h2>
          <p className="text-sm text-on-surface-variant">{(medsQ.data?.medicines ?? []).length} SKUs</p>
        </section>
        <section className="border-t p-4">
          <h2 className="font-semibold">Sync logs</h2>
          <ul className="mt-2 text-sm">
            {(syncQ.data?.logs ?? []).slice(0, 5).map((l) => (
              <li key={l.id}>
                {l.source} — {l.status}
              </li>
            ))}
          </ul>
        </section>
      </StatePanel>
    </AppShell>
  );
}