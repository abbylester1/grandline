export default function Loading() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-10" role="status" aria-busy="true" aria-label="Loading">
      <div className="gl-skeleton h-10 w-64" />
      <div className="gl-skeleton mt-4 h-64 w-full" />
    </div>
  );
}
