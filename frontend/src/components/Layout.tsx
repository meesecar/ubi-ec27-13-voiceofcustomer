import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';

export function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Workspace navigation">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            VoC
          </div>
          <div className="brand-text">
            <span className="brand-title">VoiceOfCustomer</span>
            <span className="brand-sub">Complaint Work Queue</span>
          </div>
        </div>

        <p className="nav-section-label">Workspace</p>
        <nav className="nav-list">
          <NavLink
            to="/"
            end
            className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
          >
            <span>Trends Overview</span>
          </NavLink>
          <NavLink
            to="/complaints"
            className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
          >
            <span>Complaint Queue</span>
          </NavLink>
        </nav>

        <p className="nav-section-label">Workflow</p>
        <div className="nav-list" aria-label="Upcoming modules">
          <span className="nav-link-disabled">
            <span>Ask Guidelines</span>
            <span className="nav-pill">008</span>
          </span>
          <span className="nav-link-disabled">
            <span>Approval Queue</span>
            <span className="nav-pill">010</span>
          </span>
        </div>

        <div className="sidebar-footer">
          {user ? (
            <div className="user-card">
              <span className="user-name">{user.full_name}</span>
              <span className="user-email">{user.email}</span>
              <span
                className={`role-chip ${
                  user.role === 'approver' ? 'role-chip--approver' : 'role-chip--handler'
                }`}
              >
                {user.role}
              </span>
            </div>
          ) : null}
          <button type="button" className="btn btn-sm" onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>

      <main className="main-content">
        <Outlet />
      </main>
    </div>
  );
}
