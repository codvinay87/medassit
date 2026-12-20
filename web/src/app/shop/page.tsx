"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { formatPaise } from "@/lib/format";

type CatalogItem = {
  sku: string;
  name: string;
  is_life_saving: boolean;
  price_paise: number;
};

export default function ShopPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [cartQty, setCartQty] = useState(1);
  const [placeError, setPlaceError] = useState<string | null>(null);
  const [placed, setPlaced] = useState<string | null>(null);

  const walletQ = useQuery({
    queryKey: ["wallet"],
    queryFn: () => apiFetch<{ balance_paise: number }>("/api/v1/me/wallet"),
  });

  const catalogQ = useQuery({
    queryKey: ["catalog"],
    queryFn: () => apiFetch<{ items: CatalogItem[] }>("/api/v1/catalog"),
  });

  const refresh = useCallback(async () => {
    await Promise.all([qc.refetchQueries({ queryKey: ["wallet"] }), qc.refetchQueries({ queryKey: ["catalog"] })]);
    setLastUpdated(new Date());
  }, [qc]);

  async function buyInsulin() {
    setPlaceError(null);
    setPlaced(null);
    try {
      const key = `web-${crypto.randomUUID()}`;
      const res = await apiFetch<{ order_no: string }>("/api/v1/orders", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify({
          store_code: "DS-SAKET-01",
          items: [{ sku: "INS-GLA-100", qty: cartQty }],
        }),
      });
      setPlaced(res.order_no);
      await refresh();
    } catch (e) {
      setPlaceError(e instanceof Error ? e.message : "Could not place order");
    }
  }

  const insulin = catalogQ.data?.items.find((i) => i.sku === "INS-GLA-100");

  return (
    <AppShell title="Shop" onRefresh={refresh} lastUpdated={lastUpdated}>
      <div className="mx-auto max-w-lg space-y-4 p-4">
        <StatePanel loading={catalogQ.isLoading || walletQ.isLoading} error={catalogQ.error?.message || walletQ.error?.message}>
          <p className="text-lg font-semibold" data-testid="wallet-balance">
            Wallet: {formatPaise(walletQ.data?.balance_paise ?? 0)}
          </p>
          <div className="flex gap-4 text-sm">
            <Link href="/orders" className="text-primary underline">
              My orders
            </Link>
            <Link href="/feed" className="text-primary underline">
              Area feed
            </Link>
          </div>
          {insulin ? (
            <article className="mt-4 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="font-semibold">{insulin.name}</h2>
              <p className="font-mono text-sm text-on-surface-variant">{insulin.sku}</p>
              <p className="mt-2 text-lg">{formatPaise(insulin.price_paise)}</p>
              {insulin.is_life_saving ? (
                <p className="mt-1 text-sm font-medium text-error">Life-saving medicine</p>
              ) : null}
              <label className="mt-3 block text-sm">
                Quantity
                <input
                  data-testid="qty-input"
                  type="number"
                  min={1}
                  value={cartQty}
                  onChange={(e) => setCartQty(Number(e.target.value))}
                  className="ml-2 w-20 rounded border px-2 py-1"
                />
              </label>
              <button
                data-testid="place-order"
                type="button"
                onClick={() => void buyInsulin()}
                className="mt-4 w-full min-h-touch rounded-md bg-primary font-semibold text-white"
              >
                Place order
              </button>
            </article>
          ) : (
            <p className="text-on-surface-variant">Insulin SKU not in catalog</p>
          )}
          {placeError ? <p className="text-error">{placeError}</p> : null}
          {placed ? (
            <p className="text-success" data-testid="order-placed">
              Order placed: {placed}
            </p>
          ) : null}
        </StatePanel>
      </div>
    </AppShell>
  );
}