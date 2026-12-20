"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import { homeForRoles } from "@/lib/routes";

export default function HomePage() {
  const { user } = useAuth();
  const router = useRouter();
  useEffect(() => {
    router.replace(user ? homeForRoles(user.roles) : "/login");
  }, [router, user]);
  return <p className="p-8 text-on-surface-variant">Loading…</p>;
}