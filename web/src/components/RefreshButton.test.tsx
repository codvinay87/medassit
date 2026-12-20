import { describe, expect, it, vi, afterEach } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { RefreshButton } from "./RefreshButton";

describe("RefreshButton", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("calls refetch handler without reload", () => {
    const fn = vi.fn();
    const reload = vi.fn();
    Object.defineProperty(window, "location", {
      value: { reload },
      writable: true,
    });
    render(<RefreshButton onRefresh={fn} />);
    fireEvent.click(screen.getByRole("button", { name: /refresh/i }));
    expect(fn).toHaveBeenCalledOnce();
    expect(reload).not.toHaveBeenCalled();
  });

  it("shows Updated time in IST when lastUpdated is set", () => {
    const fn = vi.fn();
    const fixed = new Date("2026-12-15T12:00:00+05:30");
    render(<RefreshButton onRefresh={fn} lastUpdated={fixed} />);
    expect(screen.getByRole("button", { name: /refresh/i }).textContent).toMatch(/Updated .* IST/);
  });
});