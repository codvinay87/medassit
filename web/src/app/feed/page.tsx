"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { formatPaise } from "@/lib/format";

type FeedTab = "trending" | "new" | "saved";

type FeedItem = {
  item_id: string;
  product_name: string;
  brand: string | null;
  category: string | null;
  price_paise: number;
  author_display: string;
  feedback: string | null;
  rating: number;
  saved: boolean;
};

export default function FeedPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<FeedTab>("trending");
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const feedQ = useQuery({
    queryKey: ["feed", tab],
    queryFn: () => apiFetch<{ items: FeedItem[] }>(`/api/v1/feed?tab=${tab}`),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["feed", tab] });
    setLastUpdated(new Date());
  }, [qc, tab]);

  async function toggleSave(item: FeedItem) {
    if (item.saved) {
      await apiFetch(`/api/v1/feed/items/${item.item_id}/save`, { method: "DELETE" });
    } else {
      await apiFetch(`/api/v1/feed/items/${item.item_id}/save`, { method: "POST" });
    }
    await refresh();
  }

  const items = feedQ.data?.items ?? [];

  return (
    <AppShell title="Area feed" onRefresh={refresh} lastUpdated={lastUpdated}>
      <FeedTabs tab={tab} onTab={setTab} />
      <StatePanel
        loading={feedQ.isLoading}
        error={feedQ.error?.message}
        empty={items.length === 0}
        emptyMessage="No posts in your area yet"
      >
        <ul className="space-y-3 p-4">
          {items.map((item) => (
            <li key={item.item_id} className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-semibold">{item.product_name}</p>
                  <p className="text-sm text-on-surface-variant">
                    {item.brand} · {formatPaise(item.price_paise)}
                  </p>
                </div>
                <button
                  type="button"
                  data-testid="feed-save-btn"
                  aria-label={item.saved ? "Remove saved post" : "Save post"}
                  className="min-h-touch min-w-touch px-2 text-sm text-primary underline"
                  onClick={() => void toggleSave(item)}
                >
                  {item.saved ? "Saved" : "Save"}
                </button>
              </div>
              <p className="mt-2 text-sm">{item.feedback}</p>
              <p className="mt-1 text-xs text-on-surface-variant">
                {item.author_display} · ★ {item.rating}
              </p>
            </li>
          ))}
        </ul>
      </StatePanel>
      <nav className="flex gap-4 border-t px-4 py-2 text-sm">
        <Link href="/shop" className="text-primary underline">
          Shop
        </Link>
        <Link href="/orders" className="text-primary underline">
          Orders
        </Link>
      </nav>
    </AppShell>
  );
}

function FeedTabs({ tab, onTab }: { tab: FeedTab; onTab: (t: FeedTab) => void }) {
  const opts: FeedTab[] = ["trending", "new", "saved"];
  return (
    <div role="tablist" aria-label="Feed filter" className="flex gap-2 border-b px-4 py-2">
      {opts.map((t) => (
        <button
          key={t}
          type="button"
          role="tab"
          aria-selected={tab === t}
          data-testid={`feed-tab-${t}`}
          className={`min-h-touch min-w-touch rounded-full px-4 py-1 text-sm capitalize ${
            tab === t ? "bg-primary text-on-primary" : "bg-surface-container text-on-surface"
          }`}
          onClick={() => onTab(t)}
        >
          {t}
        </button>
      ))}
    </div>
  );
}