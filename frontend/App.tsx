export default function App() {
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <header className="border-b border-border bg-surface px-6 py-5">
        <div className="mx-auto max-w-6xl">
          <p className="text-xl font-semibold tracking-tight">
            Net<span className="text-primary">Watch</span>
          </p>
          <p className="mt-1 text-sm text-muted">Network monitoring & discovery</p>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-12">
        <h1 className="text-3xl font-semibold tracking-tight">Network dashboard</h1>
        <section aria-labelledby="setup-heading" className="mt-6 rounded-lg border border-border bg-surface p-6">
          <h2 id="setup-heading" className="text-lg font-medium">Dashboard setup in progress</h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
            Backend integration is not configured yet. Monitoring data will appear
            here once the dashboard is connected.
          </p>
        </section>
      </main>
    </div>
  );
}
