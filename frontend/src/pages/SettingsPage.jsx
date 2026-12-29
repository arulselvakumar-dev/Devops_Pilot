import { ShieldCheck, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { API_BASE_URL } from '../services/api';
import { formatTimestamp } from '../utils/format';

export default function SettingsPage() {
  const { authRequired, user } = useAuth();

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white">Settings</h2>
        <p className="mt-1 text-sm text-slate-400">
          {authRequired
            ? 'Account details and runtime configuration summary for this DevOpsPilot instance.'
            : 'Runtime configuration summary for DevOpsPilot (database-free preview mode).'}
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <User className="h-4 w-4 text-sky-400" />
            Owner Profile
          </div>
          {authRequired ? (
            <dl className="mt-4 space-y-3 text-sm">
              <div className="flex justify-between gap-4 border-b border-slate-800/70 pb-2.5">
                <dt className="text-slate-400">Username</dt>
                <dd className="font-medium text-white">{user?.username || '—'}</dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-slate-800/70 pb-2.5">
                <dt className="text-slate-400">Email</dt>
                <dd className="font-medium text-slate-200">{user?.email || '—'}</dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-slate-800/70 pb-2.5">
                <dt className="text-slate-400">Account Status</dt>
                <dd className="font-medium text-emerald-300">
                  {user?.is_active ? 'Active' : 'Inactive'}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-400">Created At</dt>
                <dd className="text-slate-300">{formatTimestamp(user?.created_at)}</dd>
              </div>
            </dl>
          ) : (
            <div className="mt-4 rounded-lg border border-dashed border-slate-800 bg-slate-950/60 p-4 text-xs leading-relaxed text-slate-400">
              Authentication and PostgreSQL are currently turned off in preview mode. Enable{' '}
              <code className="font-mono text-sky-300">DATABASE_ENABLED=true</code> (backend)
              and <code className="font-mono text-sky-300">VITE_AUTH_REQUIRED=true</code>{' '}
              (frontend) when you are ready to create your owner account.
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <ShieldCheck className="h-4 w-4 text-sky-400" />
            Security & Runtime Boundaries
          </div>
          <dl className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between gap-4 border-b border-slate-800/70 pb-2.5">
              <dt className="text-slate-400">Backend API Base URL</dt>
              <dd className="truncate font-mono text-xs text-slate-200">{API_BASE_URL}</dd>
            </div>
            <div className="flex justify-between gap-4 border-b border-slate-800/70 pb-2.5">
              <dt className="text-slate-400">Access Mode</dt>
              <dd className="text-slate-200">
                {authRequired ? 'Single-owner authentication' : 'Preview mode (no DB)'}
              </dd>
            </div>
            <div className="flex justify-between gap-4 border-b border-slate-800/70 pb-2.5">
              <dt className="text-slate-400">Session Storage</dt>
              <dd className="text-slate-200">HttpOnly JWT cookie + CSRF header</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-slate-400">Secrets in Frontend</dt>
              <dd className="font-medium text-emerald-300">None stored</dd>
            </div>
          </dl>
        </section>
      </div>
    </div>
  );
}
