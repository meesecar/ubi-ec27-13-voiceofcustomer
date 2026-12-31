import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { extractApiErrorMessage, fetchTrends } from '../api/client';
import type { ComplaintFilterParams, TrendBucket, TrendsResponse } from '../api/types';
import { EmptyState, ErrorState, LoadingState } from '../components/StateViews';

const EMPTY_FILTERS: ComplaintFilterParams = {
  product: '',
  state: '',
  theme: '',
  date_from: '',
  date_to: '',
};

function shortLabel(value: string, maxLen = 28): string {
  return value.length > maxLen ? `${value.slice(0, maxLen - 1)}…` : value;
}

function buildQueueUrl(params: ComplaintFilterParams): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v) {
      sp.set(k, String(v));
    }
  }
  const qs = sp.toString();
  return qs ? `/complaints?${qs}` : '/complaints';
}

function formatNumber(n: number): string {
  return n.toLocaleString('en-US');
}

export function DashboardPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<ComplaintFilterParams>(EMPTY_FILTERS);
  const [data, setData] = useState<TrendsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTrends = useCallback(async (activeFilters: ComplaintFilterParams) => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchTrends(activeFilters, 10);
      setData(response);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to load trend summaries.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTrends(filters);
  }, [filters, loadTrends]);

  const hasActiveFilters = Boolean(
    filters.product || filters.state || filters.theme || filters.date_from || filters.date_to,
  );

  function updateFilter<K extends keyof ComplaintFilterParams>(
    key: K,
    value: ComplaintFilterParams[K],
  ) {
    setFilters((prev) => ({ ...prev, [key]: value }));
  }

  function clearFilters() {
    setFilters(EMPTY_FILTERS);
  }

  function drillInto(extra: Record<string, string>) {
    navigate(
      buildQueueUrl({
        product: filters.product,
        state: filters.state,
        theme: filters.theme,
        date_from: filters.date_from,
        date_to: filters.date_to,
        ...extra,
      }),
    );
  }

  const topProduct: TrendBucket | undefined = data?.by_product[0];
  const topTheme: TrendBucket | undefined = data?.by_theme[0];
  const filterOptions = data?.available_filters;

  return (
    <div>
      <header className="page-header">
        <div>
          <h1 className="page-title">Trends Overview</h1>
          <p className="page-subtitle">
            Totals match the Gold summary tables. Click any bar to inspect matching complaints.
          </p>
        </div>
        <Link className="btn btn-primary btn-sm" to={buildQueueUrl(filters)}>
          Open complaint queue
        </Link>
      </header>

      <section className="panel filter-bar" aria-label="Trend filters">
        <div>
          <label className="field-label" htmlFor="trend-product">
            Product
          </label>
          <select
            id="trend-product"
            className="select"
            value={filters.product ?? ''}
            onChange={(e) => updateFilter('product', e.target.value)}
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
          <label className="field-label" htmlFor="trend-state">
            State
          </label>
          <select
            id="trend-state"
            className="select"
            value={filters.state ?? ''}
            onChange={(e) => updateFilter('state', e.target.value)}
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
          <label className="field-label" htmlFor="trend-theme">
            Theme
          </label>
          <select
            id="trend-theme"
            className="select"
            value={filters.theme ?? ''}
            onChange={(e) => updateFilter('theme', e.target.value)}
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
          <label className="field-label" htmlFor="trend-from">
            From date
          </label>
          <input
            id="trend-from"
            className="input"
            type="date"
            value={filters.date_from ?? ''}
            onChange={(e) => updateFilter('date_from', e.target.value)}
          />
        </div>

        <div>
          <label className="field-label" htmlFor="trend-to">
            To date
          </label>
          <input
            id="trend-to"
            className="input"
            type="date"
            value={filters.date_to ?? ''}
            onChange={(e) => updateFilter('date_to', e.target.value)}
          />
        </div>

        <div className="filter-actions">
          <button
            type="button"
            className="btn btn-sm"
            onClick={clearFilters}
            disabled={!hasActiveFilters}
          >
            Clear filters
          </button>
        </div>
      </section>

      {loading ? <LoadingState label="Loading trend summaries..." /> : null}

      {!loading && error ? (
        <ErrorState message={error} onRetry={() => void loadTrends(filters)} />
      ) : null}

      {!loading && !error && data && data.total_complaints === 0 ? (
        <EmptyState
          title="No complaints match these filters"
          description="Try widening the date range or clearing a product, state, or theme filter."
          actionLabel={hasActiveFilters ? 'Clear filters' : undefined}
          onAction={hasActiveFilters ? clearFilters : undefined}
        />
      ) : null}

      {!loading && !error && data && data.total_complaints > 0 ? (
        <>
          <section className="kpi-grid" aria-label="Summary metrics">
            <div className="panel kpi-card">
              <span className="kpi-label">Total complaints</span>
              <span className="kpi-value">{formatNumber(data.total_complaints)}</span>
              <span className="kpi-note">
                {hasActiveFilters ? 'Filtered view' : 'All loaded records'}
              </span>
            </div>

            <div className="panel kpi-card">
              <span className="kpi-label">Top product</span>
              <span className="kpi-value kpi-value--sm" title={topProduct?.label}>
                {topProduct?.label ?? '—'}
              </span>
              <span className="kpi-note tabular">
                {topProduct ? `${formatNumber(topProduct.count)} complaints` : 'No data'}
              </span>
            </div>

            <div className="panel kpi-card">
              <span className="kpi-label">Top theme</span>
              <span className="kpi-value kpi-value--sm" title={topTheme?.label}>
                {topTheme?.label ?? '—'}
              </span>
              <span className="kpi-note tabular">
                {topTheme ? `${formatNumber(topTheme.count)} top-1 matches` : 'No data'}
              </span>
            </div>

            <div className="panel kpi-card">
              <span className="kpi-label">States represented</span>
              <span className="kpi-value">{formatNumber(data.by_state.length)}</span>
              <span className="kpi-note">Includes UNKNOWN when blank</span>
            </div>
          </section>

          <section className="chart-grid" aria-label="Complaint charts">
            <article className="panel chart-card">
              <div className="chart-header">
                <h2 className="chart-title">Complaints by month</h2>
                <span className="chart-hint">Chronological trend</span>
              </div>
              <div className="chart-body">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={data.by_month}
                    margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid stroke="#e6ecf1" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={{ stroke: '#dde3e8' }}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={false}
                      allowDecimals={false}
                    />
                    <Tooltip
                      contentStyle={{
                        borderColor: '#dde3e8',
                        borderRadius: 6,
                        fontSize: 12,
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="count"
                      name="Complaints"
                      stroke="#1f5aa6"
                      strokeWidth={2}
                      fill="#eef4fb"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </article>

            <article className="panel chart-card">
              <div className="chart-header">
                <h2 className="chart-title">Complaints by product</h2>
                <span className="chart-hint">Click a bar to filter queue</span>
              </div>
              <div className="chart-body">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.by_product}
                    margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid stroke="#e6ecf1" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tickFormatter={(v: string) => shortLabel(v, 18)}
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={{ stroke: '#dde3e8' }}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={false}
                      allowDecimals={false}
                    />
                    <Tooltip
                      contentStyle={{
                        borderColor: '#dde3e8',
                        borderRadius: 6,
                        fontSize: 12,
                      }}
                    />
                    <Bar
                      dataKey="count"
                      name="Complaints"
                      fill="#1f5aa6"
                      radius={[4, 4, 0, 0]}
                      cursor="pointer"
                      onClick={(entry) => {
                        if (entry?.label) {
                          drillInto({ product: String(entry.label) });
                        }
                      }}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </article>

            <article className="panel chart-card">
              <div className="chart-header">
                <h2 className="chart-title">Complaints by theme (top-1)</h2>
                <span className="chart-hint">Click a bar to filter queue</span>
              </div>
              <div className="chart-body">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.by_theme}
                    layout="vertical"
                    margin={{ top: 4, right: 16, left: 10, bottom: 0 }}
                  >
                    <CartesianGrid stroke="#e6ecf1" strokeDasharray="3 3" horizontal={false} />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={{ stroke: '#dde3e8' }}
                      allowDecimals={false}
                    />
                    <YAxis
                      type="category"
                      dataKey="label"
                      width={150}
                      tickFormatter={(v: string) => shortLabel(v, 22)}
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        borderColor: '#dde3e8',
                        borderRadius: 6,
                        fontSize: 12,
                      }}
                    />
                    <Bar
                      dataKey="count"
                      name="Complaints"
                      fill="#23704a"
                      radius={[0, 4, 4, 0]}
                      cursor="pointer"
                      onClick={(entry) => {
                        if (entry?.label) {
                          drillInto({ theme: String(entry.label) });
                        }
                      }}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </article>

            <article className="panel chart-card">
              <div className="chart-header">
                <h2 className="chart-title">Top issues</h2>
                <span className="chart-hint">Click a bar to drill down</span>
              </div>
              <div className="chart-body">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.by_issue}
                    layout="vertical"
                    margin={{ top: 4, right: 16, left: 10, bottom: 0 }}
                  >
                    <CartesianGrid stroke="#e6ecf1" strokeDasharray="3 3" horizontal={false} />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={{ stroke: '#dde3e8' }}
                      allowDecimals={false}
                    />
                    <YAxis
                      type="category"
                      dataKey="label"
                      width={160}
                      tickFormatter={(v: string) => shortLabel(v, 24)}
                      tick={{ fontSize: 11, fill: '#52606d' }}
                      tickLine={false}
                      axisLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        borderColor: '#dde3e8',
                        borderRadius: 6,
                        fontSize: 12,
                      }}
                    />
                    <Bar
                      dataKey="count"
                      name="Complaints"
                      fill="#3b74bf"
                      radius={[0, 4, 4, 0]}
                      cursor="pointer"
                      onClick={(entry) => {
                        if (entry?.label) {
                          drillInto({ issue: String(entry.label) });
                        }
                      }}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </article>
          </section>
        </>
      ) : null}
    </div>
  );
}
