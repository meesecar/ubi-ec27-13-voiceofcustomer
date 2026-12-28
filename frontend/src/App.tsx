const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export function App() {
  return (
    <main className="page">
      <header className="hero">
        <p className="eyebrow">UBI-EC27-13 · Foundation Skeleton</p>
        <h1>VoiceOfCustomer</h1>
        <p className="subtitle">
          Banking complaint intelligence, trend monitoring, guideline-grounded Q&amp;A,
          and human-approved response planning.
        </p>
      </header>

      <section className="card" aria-label="Environment configuration">
        <h2>API Configuration</h2>
        <p className="meta-row">
          <span className="meta-label">API Base URL</span>
          <code className={apiBaseUrl ? 'value-ok' : 'value-warn'}>
            {apiBaseUrl || 'Not configured (set VITE_API_BASE_URL)'}
          </code>
        </p>
        <p className="hint">
          Frontend reads this address at build/dev time from{' '}
          <code>VITE_API_BASE_URL</code> — zero hard-coded backend URLs.
        </p>
      </section>

      <section className="card" aria-label="Upcoming modules">
        <h2>Coming Next</h2>
        <ul className="module-list">
          <li>Sign-in and role-based access (handler / approver)</li>
          <li>Complaint trend dashboard and explorer</li>
          <li>Guideline-only RAG chat assistant with citations</li>
          <li>AI agent response drafts and team-lead approval queue</li>
        </ul>
      </section>
    </main>
  );
}
