import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  Box,
  Cloud,
  FileText,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Plug,
  Rocket,
  Settings,
  Terminal,
  User,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { fetchBackendHealth } from '../services/healthService';

const NAV_ITEMS = [
  { label: 'Overview', to: '/', icon: LayoutDashboard },
  { label: 'Deployments', to: '/deployments', icon: Rocket },
  { label: 'Jenkins', to: '/jenkins', icon: GitBranch },
  { label: 'Docker', to: '/docker', icon: Box },
  { label: 'AWS Infrastructure', to: '/aws', icon: Cloud },
  { label: 'Monitoring', to: '/monitoring', icon: Activity },
  { label: 'Logs', to: '/logs', icon: FileText },
  { label: 'Integrations', to: '/integrations', icon: Plug },
  { label: 'Settings', to: '/settings', icon: Settings },
];

const PAGE_TITLES = {
  '/': 'Overview',
  '/deployments': 'Deployments',
  '/jenkins': 'Jenkins Management',
  '/docker': 'Docker Management',
  '/aws': 'AWS Infrastructure',
  '/monitoring': 'Monitoring',
  '/logs': 'Centralized Logs',
  '/integrations': 'Integrations',
  '/settings': 'Settings',
};

export default function Layout() {
  const { authRequired, user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [backendState, setBackendState] = useState('checking');
  const [databaseMode, setDatabaseMode] = useState(null);

  const pageTitle = PAGE_TITLES[location.pathname] || 'DevOpsPilot';

  useEffect(() => {
    let active = true;
    async function checkBackend() {
      try {
        const res = await fetchBackendHealth();
        if (active) {
          setBackendState(res?.status === 'healthy' ? 'online' : 'offline');
          setDatabaseMode(res?.database_mode || null);
        }
      } catch {
        if (active) {
          setBackendState('offline');
          setDatabaseMode(null);
        }
      }
    }
    checkBackend();
    const timer = window.setInterval(checkBackend, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  const sidebarContent = (
    <div className="flex h-full flex-col bg-slate-900">
      <div className="flex h-16 items-center justify-between border-b border-slate-800 px-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-600/20 text-sky-400 ring-1 ring-sky-500/40">
            <Terminal className="h-4 w-4" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-semibold tracking-tight text-white">DevOpsPilot</p>
            <p className="text-[10px] uppercase tracking-wider text-slate-400">
              Full Platform · v1.0
            </p>
          </div>
        </div>
        <button
          type="button"
          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Sidebar">
        {NAV_ITEMS.map(({ label, to, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-sky-600/15 text-sky-300 ring-1 ring-sky-500/30'
                  : 'text-slate-400 hover:bg-slate-800/80 hover:text-slate-100'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800 p-4">
        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-400">
          <p className="font-medium text-slate-300">
            {authRequired ? 'Single-Owner Workspace' : 'Database-Free Preview Mode'}
          </p>
          <p className="mt-1 leading-relaxed">
            One Platform. Complete DevOps Lifecycle.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile drawer */}
      {sidebarOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-10 w-64 max-w-[85vw] border-r border-slate-800">
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-800 bg-slate-950/90 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-lg border border-slate-800 p-2 text-slate-300 hover:bg-slate-900 lg:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-base font-semibold text-white sm:text-lg">
                {pageTitle}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-3 sm:gap-4">
            {/* Live backend & DB mode indicators */}
            <div
              className="hidden items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-xs sm:flex"
              aria-live="polite"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  backendState === 'online'
                    ? 'bg-emerald-400'
                    : backendState === 'offline'
                    ? 'bg-rose-400'
                    : 'bg-amber-400'
                }`}
              />
              <span className="text-slate-300">
                API:{' '}
                {backendState === 'online'
                  ? 'Connected'
                  : backendState === 'offline'
                  ? 'Unreachable'
                  : 'Checking...'}
              </span>
            </div>

            {databaseMode === 'postponed' || !authRequired ? (
              <div className="hidden items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-300 md:flex">
                <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                <span>{authRequired ? 'DB: Postponed' : 'DB: Disabled'}</span>
              </div>
            ) : null}

            {authRequired ? (
              <>
                <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-xs">
                  <User className="h-3.5 w-3.5 text-sky-400" />
                  <span className="max-w-[120px] truncate font-medium text-slate-200">
                    {user?.username || 'Owner'}
                  </span>
                </div>

                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-200"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Logout</span>
                </button>
              </>
            ) : (
              <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-300">
                <User className="h-3.5 w-3.5 text-sky-400" />
                <span>Preview Mode</span>
              </div>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
