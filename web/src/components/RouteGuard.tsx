"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import { canAccessPath, homeForRoles } from "@/lib/routes";

export function RouteGuard({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const path = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (path === "/login") {
      if (user) router.replace(homeForRoles(user.roles));
      return;
    }
    if (!user) {
      router.replace("/login");
      return;
    }
    if (!canAccessPath(path, user.roles)) {
      router.replace(homeForRoles(user.roles));
    }
  }, [path, router, user]);

  // Never flash a page (or call its APIs) for a role that may not open it.
  if (user && path !== "/login" && !canAccessPath(path, user.roles)) return null;

  return <>{children}</>;
}