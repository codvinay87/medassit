import { DEMO_DISCLAIMER } from "@/lib/routes";

export function DemoFooter() {
  return (
    <footer className="border-t border-slate-200 bg-surface-container px-4 py-3 text-center text-sm text-on-surface-variant">
      {DEMO_DISCLAIMER}
    </footer>
  );
}