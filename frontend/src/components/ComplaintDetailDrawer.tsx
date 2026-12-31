import { useCallback, useEffect, useState } from 'react';
import { extractApiErrorMessage, fetchComplaintDetail } from '../api/client';
import type { ComplaintDetail } from '../api/types';
import { ApprovalStrip, ErrorState, LoadingState } from './StateViews';

function statusBadgeClass(status: string): string {
  if (status === 'ready_to_send') return 'badge badge--ready';
  if (status === 'rejected') return 'badge badge--rejected';
  return 'badge badge--draft';
}

export function ComplaintDetailDrawer({
  complaintId,
  onClose,
}: {
  complaintId: string | null;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<ComplaintDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchComplaintDetail(id);
      setDetail(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not load complaint details.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!complaintId) {
      setDetail(null);
      return;
    }
    void loadDetail(complaintId);
  }, [complaintId, loadDetail]);

  useEffect(() => {
    if (!complaintId) {
      return;
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [complaintId, onClose]);

  if (!complaintId) {
    return null;
  }

  const latestPlan = detail?.response_plans[0] ?? null;

  return (
    <div
      className="drawer-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label={`Complaint ${complaintId} details`}
      onClick={onClose}
    >
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <header className="drawer-header">
          <div>
            <h2 className="drawer-title">Complaint #{complaintId}</h2>
            {detail ? (
              <p className="drawer-meta tabular">
                Received {detail.date_received} · {detail.product} ·{' '}
                {detail.state ?? 'UNKNOWN'}
              </p>
            ) : null}
          </div>
          <button type="button" className="btn btn-sm" onClick={onClose}>
            Close
          </button>
        </header>

        {loading ? (
          <div style={{ padding: 24 }}>
            <LoadingState label="Loading complaint record..." />
          </div>
        ) : null}

        {!loading && error ? (
          <div style={{ padding: 24 }}>
            <ErrorState message={error} onRetry={() => void loadDetail(complaintId)} />
          </div>
        ) : null}

        {!loading && !error && detail ? (
          <div className="drawer-body">
            {/* Left column: customer message & metadata (Front-style split pane) */}
            <section className="drawer-col">
              <p className="section-heading">Customer complaint</p>
              <div>
                <p className="cell-issue">{detail.issue}</p>
                {detail.sub_issue ? (
                  <p className="drawer-meta">{detail.sub_issue}</p>
                ) : null}
              </div>

              <div className="narrative-box">
                {detail.narrative || 'No consumer narrative provided for this complaint.'}
              </div>

              <p className="section-heading" style={{ marginTop: 4 }}>
                Record metadata
              </p>
              <div className="meta-grid">
                <div>
                  <p className="meta-item-label">Company</p>
                  <p className="meta-item-value">{detail.company ?? '—'}</p>
                </div>
                <div>
                  <p className="meta-item-label">Sub-product</p>
                  <p className="meta-item-value">{detail.sub_product ?? '—'}</p>
                </div>
                <div>
                  <p className="meta-item-label">State / ZIP</p>
                  <p className="meta-item-value tabular">
                    {detail.state ?? 'UNKNOWN'}
                    {detail.zip_code ? ` · ${detail.zip_code}` : ''}
                  </p>
                </div>
                <div>
                  <p className="meta-item-label">Submitted via</p>
                  <p className="meta-item-value">{detail.submitted_via ?? '—'}</p>
                </div>
                <div>
                  <p className="meta-item-label">Company response</p>
                  <p className="meta-item-value">{detail.company_response ?? '—'}</p>
                </div>
                <div>
                  <p className="meta-item-label">Timely response</p>
                  <p className="meta-item-value">
                    {detail.timely_response === null
                      ? '—'
                      : detail.timely_response
                        ? 'Yes'
                        : 'No'}
                  </p>
                </div>
              </div>
            </section>

            {/* Right column: unmissable approval strip, themes & response plan status */}
            <section className="drawer-col">
              <p className="section-heading">Response status</p>
              <ApprovalStrip
                status={latestPlan ? latestPlan.status : 'none'}
                meta={latestPlan ? `Plan #${latestPlan.id}` : undefined}
              />

              <p className="section-heading" style={{ marginTop: 4 }}>
                Assigned themes
              </p>
              {detail.themes.length === 0 ? (
                <p className="drawer-meta">Not tagged yet.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {detail.themes.map((t) => (
                    <div className="theme-row" key={t.name}>
                      <span style={{ fontWeight: 500 }}>{t.name}</span>
                      <span className="theme-meta">
                        {t.method} · {Math.round(t.confidence * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              )}

              <p className="section-heading" style={{ marginTop: 6 }}>
                Plan history
              </p>
              {detail.response_plans.length === 0 ? (
                <p className="drawer-meta">
                  No response draft exists yet. AI drafting arrives in feature{' '}
                  <strong>009-agent</strong> and team lead approval in{' '}
                  <strong>010-approval</strong>.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {detail.response_plans.map((plan) => (
                    <div className="theme-row" key={plan.id}>
                      <span className="tabular" style={{ fontWeight: 500 }}>
                        Plan #{plan.id}
                      </span>
                      <span className={statusBadgeClass(plan.status)}>{plan.status}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        ) : null}
      </div>
    </div>
  );
}
