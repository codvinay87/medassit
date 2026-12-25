"use client";

import { formatIstTime } from "@/lib/format";

type Props = {
  onRefresh: () => void | Promise<void>;
  label?: string;
  lastUpdated?: Date | null;
};

/** R-138: refetch only — never window.location.reload */
export function RefreshButton({ onRefresh, label = "Refresh", lastUpdated }: Props) {
  const sub =
    lastUpdated != null ? `Updated ${formatIstTime(lastUpdated)} IST` : undefined;
  return (
    <button
      type="button"
      className="min-h-touch rounded-md border border-primary bg-white px-3 py-2 text-sm text-primary"
      onClick={() => void onRefresh()}
    >
      {label}
      {sub ? <span className="ml-2 text-xs text-on-surface-variant">{sub}</span> : null}
    </button>
  );
}