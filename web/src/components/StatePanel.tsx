/** R-011 loading / empty / error states */

type Props = {
  loading?: boolean;
  error?: string | null;
  empty?: boolean;
  emptyMessage?: string;
  children: React.ReactNode;
};

export function StatePanel({
  loading,
  error,
  empty,
  emptyMessage = "Nothing here yet",
  children,
}: Props) {
  if (loading) {
    return <p className="p-6 text-on-surface-variant">Loading…</p>;
  }
  if (error) {
    return (
      <div className="m-4 rounded-md border border-error bg-red-50 p-4 text-error" role="alert">
        {error}
      </div>
    );
  }
  if (empty) {
    return <p className="p-6 text-on-surface-variant">{emptyMessage}</p>;
  }
  return <>{children}</>;
}