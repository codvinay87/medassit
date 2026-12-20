export function DemoBanner() {
  if (process.env.NEXT_PUBLIC_DEMO_BANNER !== "true") return null;
  return (
    <div className="bg-error px-3 py-2 text-center text-sm font-medium text-white">
      Demo only. In an emergency call 112.
    </div>
  );
}