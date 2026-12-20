export const DEMO_DISCLAIMER =
  "Demo only. In an emergency call 112.";

export function homeForRoles(roles: string[]): string {
  if (roles.includes("customer")) return "/shop";
  if (roles.includes("medical_support") || roles.includes("admin")) return "/alerts";
  if (roles.includes("rider")) return "/rider";
  if (roles.includes("store_operator")) return "/store";
  if (roles.includes("ambulance_driver")) return "/driver";
  if (roles.includes("admin")) return "/admin";
  return "/login";
}

/** Client route guard paths per role (R-006). */
export function canAccessPath(path: string, roles: string[]): boolean {
  if (path.startsWith("/login")) return true;
  if (roles.includes("admin") && !path.startsWith("/shop") && !path.startsWith("/checkin")) return true;
  if (
    path.startsWith("/shop") ||
    path.startsWith("/orders") ||
    path.startsWith("/checkin") ||
    path.startsWith("/feed")
  ) {
    return roles.includes("customer");
  }
  if (path.startsWith("/alerts") || path.startsWith("/tickets") || path.startsWith("/calls")) {
    return roles.includes("medical_support");
  }
  if (path.startsWith("/admin")) return roles.includes("admin");
  if (path.startsWith("/rider")) return roles.includes("rider");
  if (path.startsWith("/store")) return roles.includes("store_operator");
  if (path.startsWith("/driver")) return roles.includes("ambulance_driver");
  return false;
}