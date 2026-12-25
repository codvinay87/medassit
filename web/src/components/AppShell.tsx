"use client";

import Link from "next/link";
import { useAuth } from "@/components/AuthProvider";
import { DemoBanner } from "@/components/DemoBanner";
import { DemoFooter } from "@/components/DemoFooter";
import { RefreshButton } from "@/components/RefreshButton";

type Props = {
  title: string;
  onRefresh?: () => void | Promise<void>;
  lastUpdated?: Date | null;
  children: React.ReactNode;
};

export function AppShell({ title, onRefresh, lastUpdated, children }: Props) {
  const { user, logout } = useAuth();
  return (
    <div className="flex min-h-screen flex-col bg-surface text-on-surface">
      <DemoBanner />
      <header className="flex flex-wrap items-center gap-3 border-b border-slate-200 px-4 py-3">
        <h1 className="text-lg font-semibold">{title}</h1>
        <div className="ml-auto flex items-center gap-2">
          {user?.roles.includes("admin") ? (
            <Link
              href="/alerts"
              data-testid="nav-alerts"
              className="min-h-touch rounded-md border border-slate-300 px-3 py-2 text-sm text-primary"
            >
              Alerts
            </Link>
          ) : null}
          {user ? (
            <>
              <Link href="/shop" data-testid="nav-shop" className="text-sm text-on-surface-variant">
                Shop
              </Link>
              <Link href="/admin" data-testid="nav-admin" className="text-sm text-on-surface-variant">
                Admin
              </Link>
              <Link
                href="/calls/00000000-0000-0000-0000-000000000001"
                data-testid="nav-calls-probe"
                className="sr-only"
                tabIndex={-1}
                aria-hidden
              >
                Calls route probe
              </Link>
              <Link
                href="/tickets/00000000-0000-0000-0000-000000000001"
                data-testid="nav-ticket-probe"
                className="sr-only"
                tabIndex={-1}
                aria-hidden
              >
                Tickets route probe
              </Link>
              <Link
                href="/rider"
                data-testid="nav-probe-rider"
                className="sr-only"
                tabIndex={-1}
                aria-hidden
              >
                Rider route probe
              </Link>
              <Link
                href="/driver"
                data-testid="nav-probe-driver"
                className="sr-only"
                tabIndex={-1}
                aria-hidden
              >
                Driver route probe
              </Link>
              <Link
                href="/store"
                data-testid="nav-probe-store"
                className="sr-only"
                tabIndex={-1}
                aria-hidden
              >
                Store route probe
              </Link>
            </>
          ) : null}
          {onRefresh ? (
            <RefreshButton onRefresh={onRefresh} lastUpdated={lastUpdated ?? null} />
          ) : null}
          {user ? (
            <>
              <span className="hidden text-sm text-on-surface-variant sm:inline">{user.email}</span>
              <button
                type="button"
                className="min-h-touch rounded-md border border-slate-300 px-3 py-2 text-sm"
                onClick={() => logout()}
              >
                Sign out
              </button>
            </>
          ) : (
            <Link href="/login" className="text-sm text-primary">
              Sign in
            </Link>
          )}
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <DemoFooter />
    </div>
  );
}