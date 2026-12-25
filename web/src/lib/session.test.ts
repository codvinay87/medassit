import { describe, expect, it } from "vitest";
import { clearSession, getAccessToken, setSession } from "./session";

describe("session", () => {
  it("keeps tokens in memory only", () => {
    clearSession();
    setSession({
      access_token: "a",
      refresh_token: "r",
      user: { id: "1", email: "x@demo", full_name: "X", roles: ["customer"] },
    });
    expect(getAccessToken()).toBe("a");
    if (typeof localStorage !== "undefined") {
      expect(localStorage.getItem("access_token")).toBeNull();
    }
    if (typeof sessionStorage !== "undefined") {
      expect(sessionStorage.getItem("access_token")).toBeNull();
    }
  });
});