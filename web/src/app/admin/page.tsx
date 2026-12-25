"use client";

import { useCallback, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api/client";

type AdminTab = "users" | "medicines" | "library" | "sync";

type AdminUser = {
  id: string;
  email: string;
  full_name: string;
  phone_e164: string | null;
  is_active: boolean;
  roles: string[];
};

type SyncLog = {
  id: number;
  source: string;
  level: string;
  workflow: string | null;
  node: string | null;
  message: string | null;
  execution_id: string | null;
  created_at: string;
};

const ALL_ROLES = [
  "customer",
  "admin",
  "medical_support",
  "rider",
  "ambulance_driver",
  "store_operator",
] as const;

function roleLabel(code: string): string {
  return code.replace(/_/g, " ");
}

function formatIst(iso: string): string {
  try {
    return new Date(iso).toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    });
  } catch {
    return iso;
  }
}

export default function AdminPage() {
  const { user } = useAuth();
  const isAdmin = Boolean(user?.roles.includes("admin"));
  const qc = useQueryClient();
  const [tab, setTab] = useState<AdminTab>("users");
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [userSearch, setUserSearch] = useState("");
  const [rolesTarget, setRolesTarget] = useState<AdminUser | null>(null);
  const [draftRoles, setDraftRoles] = useState<string[]>([]);
  const [rolesError, setRolesError] = useState<string | null>(null);
  const [rolesSaving, setRolesSaving] = useState(false);

  const usersQ = useQuery({
    queryKey: ["admin-users"],
    enabled: isAdmin,
    queryFn: () => apiFetch<{ users: AdminUser[] }>("/api/v1/admin/users"),
  });
  const medsQ = useQuery({
    queryKey: ["admin-meds"],
    enabled: isAdmin,
    queryFn: () =>
      apiFetch<{ medicines: Array<{ sku: string; name: string; is_life_saving: boolean }> }>(
        "/api/v1/admin/medicines",
      ),
  });
  const docsQ = useQuery({
    queryKey: ["admin-docs"],
    enabled: isAdmin,
    queryFn: () =>
      apiFetch<{
        sources: Array<{ id: string; title: string; ingested_at: string | null }>;
      }>("/api/v1/admin/docs"),
  });
  const syncQ = useQuery({
    queryKey: ["admin-sync"],
    enabled: isAdmin,
    queryFn: () => apiFetch<{ logs: SyncLog[] }>("/api/v1/admin/sync-logs"),
  });

  const refresh = useCallback(async () => {
    if (!isAdmin) return;
    await Promise.all([
      qc.refetchQueries({ queryKey: ["admin-users"] }),
      qc.refetchQueries({ queryKey: ["admin-meds"] }),
      qc.refetchQueries({ queryKey: ["admin-docs"] }),
      qc.refetchQueries({ queryKey: ["admin-sync"] }),
    ]);
    setLastUpdated(new Date());
  }, [isAdmin, qc]);

  const filteredUsers = useMemo(() => {
    const list = usersQ.data?.users ?? [];
    const q = userSearch.trim().toLowerCase();
    if (!q) return list;
    return list.filter(
      (u) => u.email.toLowerCase().includes(q) || u.full_name.toLowerCase().includes(q),
    );
  }, [usersQ.data?.users, userSearch]);

  function openRolesEditor(target: AdminUser) {
    setRolesTarget(target);
    setDraftRoles([...target.roles]);
    setRolesError(null);
  }

  function closeRolesEditor() {
    setRolesTarget(null);
    setRolesError(null);
  }

  async function saveRoles() {
    if (!rolesTarget) return;
    setRolesSaving(true);
    setRolesError(null);
    try {
      await apiFetch(`/api/v1/admin/users/${rolesTarget.id}/roles`, {
        method: "PUT",
        body: JSON.stringify({ roles: draftRoles }),
      });
      await qc.invalidateQueries({ queryKey: ["admin-users"] });
      closeRolesEditor();
    } catch (err) {
      setRolesError(err instanceof Error ? err.message : "Could not save roles");
    } finally {
      setRolesSaving(false);
    }
  }

  async function reprocessLog(logId: number) {
    await apiFetch(`/api/v1/admin/sync-logs/${logId}/reprocess`, { method: "POST" });
    await qc.invalidateQueries({ queryKey: ["admin-sync"] });
  }

  if (!isAdmin) {
    return null;
  }

  const loading = usersQ.isLoading || medsQ.isLoading || syncQ.isLoading || docsQ.isLoading;
  const error =
    usersQ.error?.message || medsQ.error?.message || syncQ.error?.message || docsQ.error?.message;

  const tabs: { id: AdminTab; label: string }[] = [
    { id: "users", label: "Users and roles" },
    { id: "medicines", label: "Medicines" },
    { id: "library", label: "Library" },
    { id: "sync", label: "Sync logs" },
  ];

  return (
    <AppShell title="Admin console" onRefresh={refresh} lastUpdated={lastUpdated}>
      <nav
        aria-label="Admin sections"
        data-testid="admin-tabs"
        className="flex flex-wrap gap-2 border-b border-slate-200 bg-white px-4"
      >
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            data-testid={`admin-tab-${t.id}`}
            onClick={() => setTab(t.id)}
            className={`min-h-touch border-b-2 px-3 py-2 text-sm font-semibold ${
              tab === t.id
                ? "border-primary text-primary"
                : "border-transparent text-on-surface-variant"
            }`}
          >
            {t.label}
          </button>
        ))}
      </nav>

      <StatePanel loading={loading} error={error}>
        <div className="mx-auto max-w-7xl p-4">
          {tab === "users" ? (
            <section data-testid="admin-panel-users" className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <input
                  type="search"
                  placeholder="Search users by name or email…"
                  value={userSearch}
                  onChange={(e) => setUserSearch(e.target.value)}
                  className="min-h-touch w-full max-w-sm rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
                <p className="text-sm text-on-surface-variant">Role changes take effect at next login.</p>
              </div>
              <div className="overflow-x-auto rounded-md border border-slate-200 bg-white">
                <table className="w-full text-left text-sm" data-testid="admin-users-table">
                  <thead className="border-b bg-surface-container-low">
                    <tr>
                      <th className="p-3 font-semibold">Name</th>
                      <th className="p-3 font-semibold">Email</th>
                      <th className="p-3 font-semibold">Phone</th>
                      <th className="p-3 font-semibold">Roles</th>
                      <th className="p-3 font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {filteredUsers.map((u) => (
                      <tr key={u.id} data-testid={`admin-user-row-${u.email}`}>
                        <td className="p-3">{u.full_name}</td>
                        <td className="p-3 text-on-surface-variant">{u.email}</td>
                        <td className="p-3 font-mono text-xs">{u.phone_e164 ?? "—"}</td>
                        <td className="p-3">
                          <div className="flex flex-wrap gap-1" data-testid={`admin-user-roles-${u.email}`}>
                            {u.roles.map((r) => (
                              <span
                                key={r}
                                className="rounded-full bg-primary-container px-2 py-0.5 text-xs font-medium text-on-primary-container"
                              >
                                {roleLabel(r)}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="p-3">
                          <button
                            type="button"
                            data-testid={`admin-edit-roles-${u.email}`}
                            className="min-h-touch rounded-md border border-slate-300 px-3 py-1 text-sm text-primary"
                            onClick={() => openRolesEditor(u)}
                          >
                            Edit roles
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}

          {tab === "medicines" ? (
            <section data-testid="admin-panel-medicines">
              <div className="overflow-x-auto rounded-md border border-slate-200 bg-white">
                <table className="w-full text-left text-sm">
                  <thead className="border-b bg-surface-container-low">
                    <tr>
                      <th className="p-3 font-semibold">SKU</th>
                      <th className="p-3 font-semibold">Name</th>
                      <th className="p-3 font-semibold">Life-saving</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {(medsQ.data?.medicines ?? []).map((m) => (
                      <tr key={m.sku}>
                        <td className="p-3 font-mono">{m.sku}</td>
                        <td className="p-3">{m.name}</td>
                        <td className="p-3">{m.is_life_saving ? "Yes" : "No"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}

          {tab === "library" ? (
            <section data-testid="admin-panel-library">
              <div className="overflow-x-auto rounded-md border border-slate-200 bg-white">
                <table className="w-full text-left text-sm">
                  <thead className="border-b bg-surface-container-low">
                    <tr>
                      <th className="p-3 font-semibold">Document</th>
                      <th className="p-3 font-semibold">Last indexed (IST)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {(docsQ.data?.sources ?? []).map((d) => (
                      <tr key={d.id}>
                        <td className="p-3">{d.title}</td>
                        <td className="p-3 text-on-surface-variant">
                          {d.ingested_at ? `${formatIst(d.ingested_at)} IST` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}

          {tab === "sync" ? (
            <section data-testid="admin-panel-sync">
              <div className="overflow-x-auto rounded-md border border-slate-200 bg-white">
                <table className="w-full text-left text-sm" data-testid="admin-sync-table">
                  <thead className="border-b bg-surface-container-low">
                    <tr>
                      <th className="p-3 font-semibold">Level</th>
                      <th className="p-3 font-semibold">Workflow / Node</th>
                      <th className="p-3 font-semibold">Message</th>
                      <th className="p-3 font-semibold">Time (IST)</th>
                      <th className="p-3 font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {(syncQ.data?.logs ?? []).map((l) => {
                      const workflowNode =
                        [l.workflow, l.node].filter(Boolean).join(" / ") || l.source || "—";
                      const isError = (l.level || "").toUpperCase() === "ERROR";
                      return (
                        <tr key={l.id} data-testid={`admin-sync-row-${l.id}`}>
                          <td className="p-3" data-testid={`sync-level-${l.id}`}>
                            <span
                              className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                                isError
                                  ? "bg-error-container text-on-error-container"
                                  : "bg-surface-container text-on-surface"
                              }`}
                            >
                              {l.level}
                            </span>
                          </td>
                          <td className="p-3 text-on-surface-variant" data-testid={`sync-workflow-${l.id}`}>
                            {workflowNode}
                          </td>
                          <td className="p-3" data-testid={`sync-message-${l.id}`}>
                            {l.message ?? "—"}
                          </td>
                          <td className="p-3 text-on-surface-variant tabular-nums">
                            {formatIst(l.created_at)} IST
                          </td>
                          <td className="p-3">
                            {isError ? (
                              <button
                                type="button"
                                data-testid={`sync-reprocess-${l.id}`}
                                className="min-h-touch rounded-md bg-primary px-3 py-1 text-sm font-semibold text-white"
                                onClick={() => void reprocessLog(l.id)}
                              >
                                Reprocess
                              </button>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}
        </div>
      </StatePanel>

      {rolesTarget ? (
        <div
          className="fixed inset-0 z-30 flex justify-end bg-black/40"
          data-testid="roles-drawer-backdrop"
        >
          <div
            role="dialog"
            aria-modal="true"
            className="flex w-full max-w-md flex-col gap-4 border-l bg-white p-6"
            data-testid="roles-drawer"
          >
            <div className="flex items-center justify-between border-b pb-2">
              <h2 className="text-lg font-semibold">Edit roles — {rolesTarget.full_name}</h2>
              <button
                type="button"
                aria-label="Close drawer"
                data-testid="roles-drawer-close"
                className="min-h-touch min-w-touch rounded-md border border-slate-300"
                onClick={closeRolesEditor}
              >
                ×
              </button>
            </div>
            <p className="text-sm text-on-surface-variant">Role changes take effect at next login.</p>
            <div className="flex flex-col gap-2">
              {ALL_ROLES.map((code) => (
                <label
                  key={code}
                  className="flex min-h-touch items-center gap-2 rounded-md border border-slate-200 p-2"
                >
                  <input
                    type="checkbox"
                    data-testid={`role-checkbox-${code}`}
                    checked={draftRoles.includes(code)}
                    onChange={(e) => {
                      setDraftRoles((prev) =>
                        e.target.checked ? [...prev, code] : prev.filter((r) => r !== code),
                      );
                    }}
                    className="h-5 w-5 rounded"
                  />
                  <span>{roleLabel(code)}</span>
                </label>
              ))}
            </div>
            {rolesError ? (
              <p role="alert" data-testid="roles-error" className="text-sm text-error">
                {rolesError}
              </p>
            ) : null}
            <button
              type="button"
              data-testid="roles-save"
              disabled={rolesSaving}
              className="min-h-touch w-full rounded-md bg-primary font-semibold text-white disabled:opacity-60"
              onClick={() => void saveRoles()}
            >
              {rolesSaving ? "Saving…" : "Save roles"}
            </button>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}