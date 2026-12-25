"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api/client";
import { useAuth } from "@/components/AuthProvider";
import { DemoFooter } from "@/components/DemoFooter";
import { homeForRoles } from "@/lib/routes";

export default function LoginPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("customer1@no-email.invalid");
  const [password, setPassword] = useState("demo-password");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const user = await login(email, password);
      setUser(user);
      router.replace(homeForRoles(user.roles));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface-container">
      <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-8">
        <h1 className="mb-2 text-2xl font-bold text-on-surface">MedQuick sign in</h1>
        <p className="mb-6 text-sm text-on-surface-variant">Demo accounts use password demo-password</p>
        <form onSubmit={onSubmit} className="space-y-4 rounded-lg bg-white p-6 shadow-sm">
          <label className="block text-sm font-medium">
            Email
            <input
              data-testid="login-email"
              className="mt-1 w-full min-h-touch rounded-md border border-slate-300 px-3 py-2"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="username"
            />
          </label>
          <label className="block text-sm font-medium">
            Password
            <input
              data-testid="login-password"
              type="password"
              className="mt-1 w-full min-h-touch rounded-md border border-slate-300 px-3 py-2"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
            />
          </label>
          {error ? (
            <p className="text-sm text-error" role="alert">
              {error}
            </p>
          ) : null}
          <button
            data-testid="login-submit"
            type="submit"
            disabled={loading}
            className="w-full min-h-touch rounded-md bg-primary font-semibold text-white disabled:opacity-60"
          >
            {loading ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
      <DemoFooter />
    </div>
  );
}