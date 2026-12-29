import { useEffect, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, Database, Lock, Mail, Server, Terminal } from 'lucide-react';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { fetchBackendHealth, fetchDatabaseHealth } from '../services/healthService';
import { extractErrorMessage } from '../utils/format';

export default function LoginPage() {
  const { authRequired, isAuthenticated, login, sessionExpired } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [apiStatus, setApiStatus] = useState('checking');
  const [dbStatus, setDbStatus] = useState({ state: 'checking', label: 'Checking...' });

  const destination = location.state?.from?.pathname || '/';

  useEffect(() => {
    let active = true;
    async function probeServices() {
      if (!authRequired) {
        try {
          const health = await fetchBackendHealth();
          if (active) setApiStatus(health?.status === 'healthy' ? 'healthy' : 'unhealthy');
        } catch {
          if (active) setApiStatus('unhealthy');
        }
        if (active) setDbStatus({ state: 'not_configured', label: 'Disabled' });
        return;
      }

      const [healthRes, dbRes] = await Promise.allSettled([
        fetchBackendHealth(),
        fetchDatabaseHealth(),
      ]);
      if (!active) return;

      if (healthRes.status === 'fulfilled' && healthRes.value?.status === 'healthy') {
        setApiStatus('healthy');
      } else {
        setApiStatus('unhealthy');
      }

      if (dbRes.status === 'fulfilled' && dbRes.value?.connected) {
        setDbStatus({ state: 'healthy', label: 'Connected' });
      } else {
        const mode = dbRes.reason?.response?.data?.database_mode;
        if (mode === 'postponed') {
          setDbStatus({ state: 'not_configured', label: 'Postponed' });
        } else {
          setDbStatus({ state: 'unhealthy', label: 'Unavailable' });
        }
      }
    }
    probeServices();
    return () => {
      active = false;
    };
  }, [authRequired]);

  if (isAuthenticated) {
    return <Navigate to={destination} replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login({ email: email.trim(), password });
      navigate(destination, { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, 'Sign-in failed. Verify your credentials.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-sky-600/20 text-sky-400 ring-1 ring-sky-500/40">
            <Terminal className="h-6 w-6" />
          </div>
          <h1 className="mt-4 text-2xl font-semibold tracking-tight text-white">
            Sign in to DevOpsPilot
          </h1>
          <p className="mt-1.5 text-sm text-slate-400">
            One Platform. Complete DevOps Lifecycle.
          </p>
        </div>

        {/* Live honest platform status */}
        <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-slate-400">
              <Server className="h-3.5 w-3.5 text-sky-400" />
              API
            </span>
            <StatusBadge
              status={apiStatus === 'checking' ? 'data_unavailable' : apiStatus}
              label={
                apiStatus === 'healthy'
                  ? 'Online'
                  : apiStatus === 'unhealthy'
                  ? 'Offline'
                  : 'Checking...'
              }
            />
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-slate-400">
              <Database className="h-3.5 w-3.5 text-sky-400" />
              DB
            </span>
            <StatusBadge
              status={dbStatus.state === 'checking' ? 'data_unavailable' : dbStatus.state}
              label={dbStatus.label}
            />
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6 shadow-xl">
          {dbStatus.state === 'not_configured' ? (
            <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs leading-relaxed text-amber-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <span>
                PostgreSQL is currently postponed (<code className="font-mono">DATABASE_ENABLED=false</code>).
                Persistent sign-in and integration storage require a configured PostgreSQL database.
              </span>
            </div>
          ) : null}

          {sessionExpired ? (
            <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <span>Your session expired. Please sign in again to continue.</span>
            </div>
          ) : null}

          {error ? (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="login-email"
                className="mb-1.5 block text-xs font-medium text-slate-300"
              >
                Email address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  id="login-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="owner@example.com"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-10 pr-3 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="mb-1.5 block text-xs font-medium text-slate-300"
              >
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  id="login-password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-10 pr-3 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-400">
            {authRequired ? (
              <>
                Setting up for the first time?{' '}
                <Link
                  to="/register"
                  className="font-medium text-sky-400 hover:text-sky-300"
                >
                  Create owner account
                </Link>
              </>
            ) : (
              <Link
                to="/"
                className="font-medium text-sky-400 hover:text-sky-300"
              >
                Open Dashboard (Preview Mode)
              </Link>
            )}
          </p>
        </div>

        <p className="text-center text-[11px] text-slate-500">
          Sessions use HttpOnly JWT cookies with double-submit CSRF protection.
        </p>
      </div>
    </div>
  );
}
