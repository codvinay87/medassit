/** R-142: color + text label */

const styles: Record<string, string> = {
  green: "bg-green-100 text-green-900 border-green-300",
  amber: "bg-amber-100 text-amber-900 border-amber-300",
  red: "bg-red-100 text-red-900 border-red-300",
  slate: "bg-slate-100 text-slate-800 border-slate-300",
};

export function StatusPill({
  tone,
  label,
}: {
  tone: keyof typeof styles;
  label: string;
}) {
  return (
    <span
      className={`inline-flex min-h-touch items-center rounded-full border px-3 py-1 text-sm font-medium ${styles[tone]}`}
    >
      {label}
    </span>
  );
}