import { useEffect, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { AlertCircle, Lock, Mail, ShieldCheck, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { fetchRegistrationStatus } from '../services/authService';
import { extractErrorMessage, isDatabaseUnavailableError } from '../utils/format';

export default function RegisterPage() {
  const { authRequired, isAuthenticated, register } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [registrationOpen, setRegistrationOpen] = useState(true);
  const [registrationPolicy, setRegistrationPolicy] = useState('single_owner');
  const [dbUnavailable, setDbUnavailable] = useState(!authRequired);
  const [checkingPolicy, setCheckingPolicy] = useState(authRequired);

  useEffect(() => {
    if (!authRequired) {
      setDbUnavailable(true);
      setCheckingPolicy(false);
      return undefined;
    }

    let active = true;
    async function loadPolicy() {
      try {
        const res = await fetchRegistrationStatus();
        if (active) {
          setRegistrationOpen(Boolean(res.registration_open));
          setRegistrationPolicy(res.policy || 'single_owner');
          setDbUnavailable(false);
        }
      } catch (err) {
        if (active) {
          if (isDatabaseUnavailableError(err)) {
            setDbUnavailable(true);
          } else {
            setError(extractErrorMessage(err, 'Unable to verify registration policy.'));
          }
        }
      } finally {
        if (active) {
          setCheckingPolicy(false);
        }
      }
    }
    loadPolicy();
    return () => {
      active = false;
    };
  }, [authRequired]);

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');

    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      await register({
        username: username.trim(),
        email: email.trim(),
        password,
      });
      navigate('/', { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, 'Registration failed.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <img
            src="/favicon.svg"
            alt="DevOpsPilot logo"
            className="mx-auto h-12 w-12 rounded-xl shadow-lg shadow-sky-500/10"
          />
          <h1 className="mt-4 text-2xl font-semibold tracking-tight text-white">
            {registrationPolicy === 'open' ? 'Create Account' : 'Owner Account Setup'}
          </h1>
          <p className="mt-1.5 text-sm text-slate-400">
            {registrationPolicy === 'open'
              ? 'Public registration is enabled for this DevOpsPilot instance.'
              : 'DevOpsPilot enforces a single-owner registration policy.'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6 shadow-xl">
          {!checkingPolicy && !registrationOpen ? (
            <div className="space-y-4 text-center">
              <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full border border-amber-500/30 bg-amber-500/10 text-amber-400">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-white">
                Registration Closed
              </h2>
              <p className="text-sm text-slate-400">
                An owner account already exists for this DevOpsPilot instance. Unrestricted
                public registration is disabled.
              </p>
              <Link
                to="/login"
                className="inline-flex w-full items-center justify-center rounded-lg bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-sky-500"
              >
                Return to Sign In
              </Link>
            </div>
          ) : (
            <>
              {dbUnavailable ? (
                <div
                  role="alert"
                  className="mb-4 flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs leading-relaxed text-amber-200"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                  <span>
                    Owner registration requires a configured PostgreSQL database. PostgreSQL
                    is currently postponed, so accounts cannot be created yet.
                  </span>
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
                    htmlFor="reg-username"
                    className="mb-1.5 block text-xs font-medium text-slate-300"
                  >
                    Username
                  </label>
                  <div className="relative">
                    <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      id="reg-username"
                      type="text"
                      required
                      minLength={3}
                      maxLength={50}
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="devops_owner"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-10 pr-3 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="reg-email"
                    className="mb-1.5 block text-xs font-medium text-slate-300"
                  >
                    Email address
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      id="reg-email"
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
                    htmlFor="reg-password"
                    className="mb-1.5 block text-xs font-medium text-slate-300"
                  >
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      id="reg-password"
                      type="password"
                      required
                      minLength={12}
                      autoComplete="new-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="At least 12 chars (A-Z, a-z, 0-9, symbol)"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-10 pr-3 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="reg-confirm"
                    className="mb-1.5 block text-xs font-medium text-slate-300"
                  >
                    Confirm password
                  </label>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      id="reg-confirm"
                      type="password"
                      required
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter password"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-10 pr-3 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={submitting || dbUnavailable}
                  className="w-full rounded-lg bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {submitting
                    ? 'Creating account...'
                    : registrationPolicy === 'open'
                      ? 'Create Account'
                      : 'Create Owner Account'}
                </button>
              </form>

              <p className="mt-5 text-center text-xs text-slate-400">
                Already have an account?{' '}
                <Link
                  to="/login"
                  className="font-medium text-sky-400 hover:text-sky-300"
                >
                  Sign in
                </Link>
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
