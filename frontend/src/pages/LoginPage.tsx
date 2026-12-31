import { useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { extractApiErrorMessage } from '../api/client';
import { useAuth } from '../auth/AuthContext';

interface LocationState {
  from?: string;
}

export function LoginPage() {
  const { isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget = (location.state as LocationState | null)?.from || '/';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (isAuthenticated) {
    return <Navigate to={redirectTarget} replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim() || !password) {
      setErrorMessage('Enter both your email address and password.');
      return;
    }
    setSubmitting(true);
    setErrorMessage(null);
    try {
      await login(email, password);
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setErrorMessage(extractApiErrorMessage(err, 'Incorrect email or password.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <div className="panel login-card">
        <div className="login-brand">
          <div className="brand-mark" aria-hidden="true">
            VoC
          </div>
          <div>
            <h1 className="login-title">VoiceOfCustomer</h1>
            <p className="login-subtitle">Sign in to open the complaint work queue</p>
          </div>
        </div>

        <form className="login-form" onSubmit={handleSubmit} noValidate>
          {errorMessage ? (
            <div className="alert-error" role="alert">
              {errorMessage}
            </div>
          ) : null}

          <div>
            <label className="field-label" htmlFor="login-email">
              Work email
            </label>
            <input
              id="login-email"
              className="input"
              type="email"
              autoComplete="username"
              placeholder="handler@example.local"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={submitting}
              required
            />
          </div>

          <div>
            <label className="field-label" htmlFor="login-password">
              Password
            </label>
            <input
              id="login-password"
              className="input"
              type="password"
              autoComplete="current-password"
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={submitting}
              required
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Signing in...' : 'Sign in'}
          </button>
        </form>

        <p className="login-note">
          Use the seeded <strong>handler</strong> or <strong>approver</strong> account from your
          local <code>.env</code> file. Passwords are never stored in browser code.
        </p>
      </div>
    </div>
  );
}
