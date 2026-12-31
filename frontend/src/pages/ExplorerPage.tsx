import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { extractApiErrorMessage, fetchComplaints, fetchTrends } from '../api/client';
import type {
  ComplaintFilterParams,
  ComplaintListResponse,
  FilterOptions,
} from '../api/types';
import { ComplaintDetailDrawer } from '../components/ComplaintDetailDrawer';
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews';

const PAGE_SIZE = 25;

function filtersFromSearchParams(sp: URLSearchParams): ComplaintFilterParams {
  return {
    product: sp.get('product') ?? '',
    issue: sp.get('issue') ?? '',
    state: sp.get('state') ?? '',
    theme: sp.get('theme') ?? '',
    q: sp.get('q') ?? '',
    date_from: sp.get('date_from') ?? '',
    date_to: sp.get('date_to') ?? '',
  };
}

export function ExplorerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [draftQ, setDraftQ] = useState(() => searchParams.get('q') ?? '');
  const [filterOptions, setFilterOptions] = useState<FilterOptions | null>(null);
  const [data, setData] = useState<ComplaintListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const pageParam = Number(searchParams.get('page') ?? '1');
  const page = Number.isFinite(pageParam) && pageParam >= 1 ? Math.floor(pageParam) : 1;
  const activeFilters = filtersFromSearchParams(searchParams);

  useEffect(() => {
    setDraftQ(searchParams.get('q') ?? '');
  }, [searchParams]);

  useEffect(() => {
    let active = true;
    fetchTrends({}, 5)
      .then((res) => {
        if (active) {
          setFilterOptions(res.available_filters);
        }
      })
      .catch(() => {
        // Dropdown options are helpful but non-blocking if /trends fails.
      });
    return () => {
      active = false;
    };
  }, []);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchComplaints(
        filtersFromSearchParams(searchParams),
        page,
        PAGE_SIZE,
      );
      setData(response);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to load complaints.'));
    } finally {
      setLoading(false);
    }
  }, [searchParams, page]);

  useEffect(() => {
    void loadComplaints();
  }, [loadComplaints]);

  function setParam(key: string, value: string, resetPage = true) {
    const next = new URLSearchParams(searchParams);
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    if (resetPage) {
      next.set('page', '1');
    }
    setSearchParams(next);
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setParam('q', draftQ.trim(), true);
  }

  function clearAllFilters() {
    setDraftQ('');
    setSearchParams({});
  }

  const hasFilters = Boolean(
    activeFilters.product ||
      activeFilters.issue ||
      activeFilters.state ||
      activeFilters.theme ||
      activeFilters.q ||
      activeFilters.date_from ||
      activeFilters.date_to,
  );

  const startIndex = data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0;
  const endIndex =
    data && data.total > 0 ? Math.min(data.page * data.page_size, data.total) : 0;

  return (
    <div>
      <header className="page-header">
        <div>
          <h1 className="page-title">Complaint Queue</h1>
          <p className="page-subtitle">
            Sorted newest first with deterministic ID tie-breaking. Click any row to read the full
            story.
          </p>
        </div>
        {data ? (
          <span className="badge tabular">{data.total.toLocaleString('en-US')} total</span>
        ) : null}
      </header>

      <form className="panel filter-bar" onSubmit={handleSearchSubmit} aria-label="Queue filters">
        <div className="filter-search">
          <label className="field-label" htmlFor="queue-search">
            Search ID, issue, company, or narrative
          </label>
          <input
            id="queue-search"
            className="input"
            type="search"
            placeholder="e.g. unexpected fee or 100%"
            value={draftQ}
            onChange={(e) => setDraftQ(e.target.value)}
          />
        </div>

        <div>
          <label className="field-label" htmlFor="queue-product">
            Product
          </label>
          <select
            id="queue-product"
            className="select"
            value={activeFilters.product ?? ''}
            onChange={(e) => setParam('product', e.target.value)}
          >
            <option value="">All products</option>
            {(filterOptions?.products ?? []).map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" htmlFor="queue-state">
            State
          </label>
          <select
            id="queue-state"
            className="select"
            value={activeFilters.state ?? ''}
            onChange={(e) => setParam('state', e.target.value)}
          >
            <option value="">All states</option>
            {(filterOptions?.states ?? []).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" htmlFor="queue-theme">
            Theme
          </label>
          <select
            id="queue-theme"
            className="select"
            value={activeFilters.theme ?? ''}
            onChange={(e) => setParam('theme', e.target.value)}
          >
            <option value="">All themes</option>
            {(filterOptions?.themes ?? []).map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
            <option value="untagged">untagged</option>
          </select>
        </div>

        <div>
          <label className="field-label" htmlFor="queue-from">
            From date
          </label>
          <input
            id="queue-from"
            className="input"
            type="date"
            value={activeFilters.date_from ?? ''}
            onChange={(e) => setParam('date_from', e.target.value)}
          />
        </div>

        <div>
          <label className="field-label" htmlFor="queue-to">
            To date
          </label>
          <input
            id="queue-to"
            className="input"
            type="date"
            value={activeFilters.date_to ?? ''}
            onChange={(e) => setParam('date_to', e.target.value)}
          />
        </div>

        <div className="filter-actions">
          <button type="submit" className="btn btn-primary btn-sm">
            Apply
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={clearAllFilters}
            disabled={!hasFilters && !draftQ}
          >
            Clear
          </button>
        </div>
      </form>

      {activeFilters.issue ? (
        <div style={{ marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
          <span className="badge">Issue filter: {activeFilters.issue}</span>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => setParam('issue', '')}
          >
            Remove
          </button>
        </div>
      ) : null}

      {loading ? <LoadingState label="Loading complaints..." /> : null}

      {!loading && error ? (
        <ErrorState message={error} onRetry={() => void loadComplaints()} />
      ) : null}

      {!loading && !error && data && data.items.length === 0 ? (
        <EmptyState
          title="No complaints found"
          description="Try a different keyword or clear the active filters."
          actionLabel={hasFilters ? 'Clear filters' : undefined}
          onAction={hasFilters ? clearAllFilters : undefined}
        />
      ) : null}

      {!loading && !error && data && data.items.length > 0 ? (
        <section className="panel">
          <div className="table-wrap">
            <table className="queue-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Received</th>
                  <th>Issue &amp; snippet</th>
                  <th>Product</th>
                  <th>State</th>
                  <th>Themes</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <tr
                    key={item.complaint_id}
                    className={`queue-row ${
                      selectedId === item.complaint_id ? 'queue-row--selected' : ''
                    }`}
                    onClick={() => setSelectedId(item.complaint_id)}
                  >
                    <td className="cell-id">{item.complaint_id}</td>
                    <td className="cell-date">{item.date_received}</td>
                    <td>
                      <div className="cell-issue">{item.issue}</div>
                      {item.narrative_preview ? (
                        <div className="cell-preview">{item.narrative_preview}</div>
                      ) : null}
                    </td>
                    <td>{item.product}</td>
                    <td className="tabular">{item.state ?? 'UNKNOWN'}</td>
                    <td>
                      {item.themes.length === 0 ? (
                        <span className="badge">untagged</span>
                      ) : (
                        <div className="badge-list">
                          {item.themes.slice(0, 2).map((t) => (
                            <span className="badge" key={t}>
                              <span className="badge-dot" aria-hidden="true" />
                              {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pagination-bar">
            <span>
              Showing {startIndex.toLocaleString('en-US')}–{endIndex.toLocaleString('en-US')} of{' '}
              {data.total.toLocaleString('en-US')}
            </span>
            <div className="pagination-controls">
              <button
                type="button"
                className="btn btn-sm"
                disabled={data.page <= 1}
                onClick={() => setParam('page', String(data.page - 1), false)}
              >
                Previous
              </button>
              <span>
                Page {data.page} of {Math.max(data.total_pages, 1)}
              </span>
              <button
                type="button"
                className="btn btn-sm"
                disabled={data.page >= data.total_pages}
                onClick={() => setParam('page', String(data.page + 1), false)}
              >
                Next
              </button>
            </div>
          </div>
        </section>
      ) : null}

      <ComplaintDetailDrawer complaintId={selectedId} onClose={() => setSelectedId(null)} />
    </div>
  );
}
