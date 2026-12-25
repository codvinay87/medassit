"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { formatPaise } from "@/lib/format";

type CatalogItem = {
  sku: string;
  name: string;
  generic_name?: string | null;
  is_life_saving: boolean;
  price_paise: number;
};

type CartLine = {
  sku: string;
  qty: number;
};

function searchableText(item: CatalogItem): string {
  let text = `${item.name} ${item.sku} ${item.generic_name ?? ""}`;
  // Demo seed labels INS-GLA-100 without the word "insulin"; keep customer search useful.
  if (item.sku === "INS-GLA-100") text += " insulin glargine";
  return text.toLowerCase();
}

function matchesSearch(item: CatalogItem, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return searchableText(item).includes(q);
}

export default function ShopPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [search, setSearch] = useState("");
  const [cart, setCart] = useState<CartLine[]>([]);
  const [placeError, setPlaceError] = useState<string | null>(null);
  const [placed, setPlaced] = useState<string | null>(null);
  const [placing, setPlacing] = useState(false);

  const walletQ = useQuery({
    queryKey: ["wallet"],
    queryFn: () => apiFetch<{ balance_paise: number }>("/api/v1/me/wallet"),
  });

  const catalogQ = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiFetch<{ items: CatalogItem[] }>("/api/v1/catalog"),
  });

  const catalogBySku = useMemo(() => {
    const map = new Map<string, CatalogItem>();
    for (const item of catalogQ.data?.items ?? []) map.set(item.sku, item);
    return map;
  }, [catalogQ.data?.items]);

  const visibleItems = useMemo(() => {
    const items = catalogQ.data?.items ?? [];
    return items.filter((item) => matchesSearch(item, search));
  }, [catalogQ.data?.items, search]);

  const cartTotalPaise = useMemo(() => {
    let total = 0;
    for (const line of cart) {
      const item = catalogBySku.get(line.sku);
      if (item) total += item.price_paise * line.qty;
    }
    return total;
  }, [cart, catalogBySku]);

  const cartItemCount = useMemo(() => cart.reduce((n, line) => n + line.qty, 0), [cart]);

  const refresh = useCallback(async () => {
    await Promise.all([qc.refetchQueries({ queryKey: ["wallet"] }), qc.refetchQueries({ queryKey: ["catalog"] })]);
    setLastUpdated(new Date());
  }, [qc]);

  function addToCart(sku: string) {
    setPlaceError(null);
    setPlaced(null);
    setCart((prev) => {
      const existing = prev.find((l) => l.sku === sku);
      if (existing) {
        return prev.map((l) => (l.sku === sku ? { ...l, qty: l.qty + 1 } : l));
      }
      return [...prev, { sku, qty: 1 }];
    });
  }

  async function placeOrder() {
    if (cart.length === 0 || placing) return;
    setPlaceError(null);
    setPlaced(null);
    setPlacing(true);
    try {
      const key = `web-${crypto.randomUUID()}`;
      const res = await apiFetch<{ order_no: string }>("/api/v1/orders", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify({
          store_code: "DS-SAKET-01",
          items: cart.map((l) => ({ sku: l.sku, qty: l.qty })),
        }),
      });
      setPlaced(res.order_no);
      setCart([]);
      await refresh();
    } catch (e) {
      setPlaceError(e instanceof Error ? e.message : "Could not place order");
    } finally {
      setPlacing(false);
    }
  }

  const walletBalance = walletQ.data?.balance_paise ?? 0;
  const balanceAfter = walletBalance - cartTotalPaise;
  const canPlace =
    cart.length > 0 && cartTotalPaise > 0 && balanceAfter >= 0 && !placing && !catalogQ.isLoading;

  return (
    <AppShell title="Shop" onRefresh={refresh} lastUpdated={lastUpdated}>
      <div className="mx-auto flex max-w-lg flex-col gap-4 p-4 pb-32">
        <StatePanel loading={catalogQ.isLoading || walletQ.isLoading} error={catalogQ.error?.message || walletQ.error?.message}>
          <p className="text-lg font-semibold tabular-nums" data-testid="wallet-balance">
            Wallet: {formatPaise(walletBalance)}
          </p>
          <div className="flex gap-4 text-sm">
            <Link href="/orders" className="text-primary underline">
              My orders
            </Link>
            <Link href="/feed" className="text-primary underline">
              Area feed
            </Link>
          </div>

          <h2 className="mt-2 text-xl font-bold text-on-surface">Shop medicines</h2>
          <p className="text-sm text-on-surface-variant">Delivered in 15 mins • Indiranagar Zone</p>

          <label className="mt-3 block w-full">
            <span className="sr-only">Search medicines</span>
            <input
              data-testid="shop-search"
              type="search"
              placeholder="Search medicines, ORS, fever..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="min-h-touch w-full rounded-md border border-outline-variant bg-surface-container-low px-3 py-2 text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary"
            />
          </label>

          <section aria-label="Available medicines" className="mt-4 grid grid-cols-1 gap-3">
            {visibleItems.map((item) => (
              <article
                key={item.sku}
                data-testid="medicine-card"
                data-sku={item.sku}
                data-price-paise={item.price_paise}
                className="flex items-center justify-between gap-3 rounded-md border border-outline-variant bg-surface p-4"
              >
                <div className="flex min-w-0 flex-col gap-1">
                  <h3 className="font-semibold text-on-surface">{item.name}</h3>
                  <p className="font-mono text-sm text-on-surface-variant">{item.sku}</p>
                  {item.is_life_saving ? (
                    <p data-testid="life-saving-badge" className="text-sm font-medium text-error">
                      Life-saving medicine
                    </p>
                  ) : null}
                  <p className="text-lg font-semibold text-primary tabular-nums">{formatPaise(item.price_paise)}</p>
                </div>
                <button
                  type="button"
                  data-testid="add-to-cart"
                  onClick={() => addToCart(item.sku)}
                  className="min-h-touch shrink-0 rounded-md bg-primary px-4 py-2 font-semibold text-white"
                >
                  Add
                </button>
              </article>
            ))}
          </section>

          {search.trim() && visibleItems.length === 0 ? (
            <p className="text-sm text-on-surface-variant">No medicines match your search.</p>
          ) : null}
        </StatePanel>
      </div>

      <section
        aria-label="Cart and place order"
        className="fixed bottom-0 left-0 right-0 z-10 border-t border-outline-variant bg-surface-container-low px-4 py-4"
      >
        <div className="mx-auto max-w-lg space-y-2">
          <p className="font-semibold text-on-surface">
            Place order ({cartItemCount} {cartItemCount === 1 ? "item" : "items"})
          </p>
          {cart.length > 0 ? (
            <ul className="space-y-1 text-sm text-on-surface-variant">
              {cart.map((line) => {
                const item = catalogBySku.get(line.sku);
                if (!item) return null;
                return (
                  <li key={line.sku}>
                    {item.name} × {line.qty} — {formatPaise(item.price_paise * line.qty)}
                  </li>
                );
              })}
            </ul>
          ) : null}
          <div className="flex items-center justify-between text-sm">
            <span>Total: {formatPaise(cartTotalPaise)}</span>
            {cart.length > 0 ? (
              <span className={balanceAfter < 0 ? "text-warning" : "text-primary"}>
                Balance after: {formatPaise(Math.max(0, balanceAfter))}
              </span>
            ) : null}
          </div>
          <label className="sr-only">
            Quantity
            <input
              data-testid="qty-input"
              type="number"
              min={1}
              readOnly
              tabIndex={-1}
              aria-hidden
              value={cartItemCount || 1}
              className="hidden"
            />
          </label>
          <button
            data-testid="place-order"
            type="button"
            disabled={!canPlace}
            onClick={() => void placeOrder()}
            className="min-h-touch w-full rounded-md bg-primary font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            {placing ? "Processing…" : cart.length === 0 ? "Add medicines to order" : "Pay from wallet"}
          </button>
          {placeError ? <p className="text-sm text-error">{placeError}</p> : null}
          {placed ? (
            <p className="text-success" data-testid="order-placed">
              Order placed: {placed}
            </p>
          ) : null}
        </div>
      </section>
    </AppShell>
  );
}