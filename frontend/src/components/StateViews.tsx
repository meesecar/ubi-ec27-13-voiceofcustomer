import type { ResponsePlanStatus } from '../api/types';

export function LoadingState({ label = 'Loading data...' }: { label?: string }) {
  return (
    <div className="panel state-box" role="status" aria-live="polite">
      <div className="spinner" aria-hidden="true" />
      <p className="state-title">{label}</p>
    </div>
  );
}

export function EmptyState({
  title = 'No matching complaints',
  description = 'Try clearing or widening your filters to see more results.',
  actionLabel,
  onAction,
}: {
  title?: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div className="panel state-box">
      <p className="state-title">{title}</p>
      <p className="state-desc">{description}</p>
      {actionLabel && onAction ? (
        <button type="button" className="btn btn-sm" onClick={onAction}>
          {actionLabel}
        </button>
      ) : null}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="panel state-box state-box--error" role="alert">
      <p className="state-title">Could not load data</p>
      <p className="state-desc">{message}</p>
      {onRetry ? (
        <button type="button" className="btn btn-sm" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function ApprovalStrip({
  status,
  meta,
}: {
  status: ResponsePlanStatus | 'none';
  meta?: string;
}) {
  if (status === 'ready_to_send') {
    return (
      <div className="approval-strip approval-strip--ready" role="status">
        <span className="approval-strip-left">
          <span className="approval-dot" aria-hidden="true" />
          Ready to send: approved by team lead
        </span>
        {meta ? <span className="approval-strip-meta tabular">{meta}</span> : null}
      </div>
    );
  }
  if (status === 'rejected') {
    return (
      <div className="approval-strip approval-strip--rejected" role="status">
        <span className="approval-strip-left">
          <span className="approval-dot" aria-hidden="true" />
          Rejected: needs revision before sending
        </span>
        {meta ? <span className="approval-strip-meta tabular">{meta}</span> : null}
      </div>
    );
  }
  if (status === 'draft') {
    return (
      <div className="approval-strip approval-strip--draft" role="status">
        <span className="approval-strip-left">
          <span className="approval-dot" aria-hidden="true" />
          Draft: needs team lead approval
        </span>
        {meta ? <span className="approval-strip-meta tabular">{meta}</span> : null}
      </div>
    );
  }
  return (
    <div className="approval-strip approval-strip--draft" role="status">
      <span className="approval-strip-left">
        <span className="approval-dot" aria-hidden="true" />
        No draft yet · Nothing sends without team lead approval
      </span>
      {meta ? <span className="approval-strip-meta tabular">{meta}</span> : null}
    </div>
  );
}
