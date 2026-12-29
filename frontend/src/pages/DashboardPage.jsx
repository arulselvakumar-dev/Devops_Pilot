import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertCircle,
  Box,
  CheckCircle2,
  Cloud,
  Database,
  GitBranch,
  History,
  RefreshCw,
  Rocket,
  Server,
  XCircle,
} from 'lucide-react';
import LoadingSpinner from '../components/LoadingSpinner';
import MetricCard from '../components/MetricCard';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import {
  fetchDashboardActivities,
  fetchDashboardOverview,
} from '../services/dashboardService';
import {
  fetchBackendHealth,
  fetchDatabaseHealth,
} from '../services/healthService';
import { extractErrorMessage, formatTimestamp } from '../utils/format';

const PREVIEW_INTEGRATIONS = [
  { integration_type: 'jenkins', display_name: 'Jenkins', configured: false, connection_status: 'not_connected', endpoint_url: null, planned_phase: 'Phase 2' },
  { integration_type: 'docker', display_name: 'Docker', configured: false, connection_status: 'not_connected', endpoint_url: null, planned_phase: 'Phase 3' },
  { integration_type: 'aws', display_name: 'AWS', configured: false, connection_status: 'not_connected', endpoint_url: null, planned_phase: 'Phase 4' },
  { integration_type: 'github', display_name: 'GitHub', configured: false, connection_status: 'not_connected', endpoint_url: null, planned_phase: 'Phase 2' },
  { integration_type: 'prometheus', display_name: 'Prometheus', configured: false, connection_status: 'not_connected', endpoint_url: null, planned_phase: 'Phase 5' },
  { integration_type: 'grafana', display_name: 'Grafana', configured: false, connection_status: 'not_connected', endpoint_url: null, planned_phase: 'Phase 5' },
];

function buildPreviewOverview() {
  return {
    total_configured_integrations: 0,
    total_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Deployment orchestration and history tracking are scheduled for Phase 6.', planned_phase: 'Phase 6' },
    successful_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'No deployment pipeline has been executed yet. Scheduled for Phase 6.', planned_phase: 'Phase 6' },
    failed_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'No deployment pipeline has been executed yet. Scheduled for Phase 6.', planned_phase: 'Phase 6' },
    running_containers: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Docker Engine API integration is scheduled for Phase 3.', planned_phase: 'Phase 3' },
    jenkins_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Jenkins REST API integration is scheduled for Phase 2.', planned_phase: 'Phase 2' },
    aws_connection_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'AWS Boto3 (EC2 & ECR) integration is scheduled for Phase 4.', planned_phase: 'Phase 4' },
    monitoring_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Prometheus, Alertmanager, Grafana, and Loki integrations are scheduled for Phase 5.', planned_phase: 'Phase 5' },
    integrations: PREVIEW_INTEGRATIONS,
  };
}

export default function DashboardPage() {
  const { authRequired } = useAuth();
  const [overview, setOverview] = useState(null);
  const [activities, setActivities] = useState([]);
  const [backendHealth, setBackendHealth] = useState(null);
  const [dbHealth, setDbHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError('');

    try {
      if (!authRequired) {
        // Database-free preview mode: probe only the live DB-independent health endpoint.
        try {
          const health = await fetchBackendHealth();
          setBackendHealth(health);
        } catch {
          setBackendHealth({ status: 'unhealthy' });
        }
        setDbHealth({
          status: 'not_configured',
          connected: false,
          database_mode: 'postponed',
        });
        setOverview(buildPreviewOverview());
        setActivities([]);
        return;
      }

      const [overviewRes, activityRes, healthRes, dbRes] = await Promise.allSettled([
        fetchDashboardOverview(),
        fetchDashboardActivities(10),
        fetchBackendHealth(),
        fetchDatabaseHealth(),
      ]);

      if (overviewRes.status === 'fulfilled') {
        setOverview(overviewRes.value);
      } else {
        setError(
          extractErrorMessage(
            overviewRes.reason,
            'Failed to load dashboard overview from backend.'
          )
        );
      }

      if (activityRes.status === 'fulfilled') {
        setActivities(activityRes.value);
      }

      if (healthRes.status === 'fulfilled') {
        setBackendHealth(healthRes.value);
      } else {
        setBackendHealth({ status: 'unhealthy' });
      }

      if (dbRes.status === 'fulfilled') {
        setDbHealth(dbRes.value);
      } else {
        const dbData = dbRes.reason?.response?.data;
        setDbHealth({
          status: dbData?.status || 'unhealthy',
          connected: false,
          database_mode: dbData?.database_mode || null,
          error: dbData?.error || 'DatabaseConnectionError',
          message: dbData?.message || null,
        });
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [authRequired]);

  useEffect(() => {
    loadDashboard(false);
  }, [loadDashboard]);

  if (loading) {
    return <LoadingSpinner label="Loading live platform status..." />;
  }

  return (
    <div className="space-y-6">
      {/* Top banner */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Platform Overview</h2>
          <p className="text-sm text-slate-400">
            {authRequired
              ? 'Live backend and PostgreSQL health. External integrations show honest unconfigured states until their roadmap phase is implemented.'
              : 'Previewing DevOpsPilot without PostgreSQL. Backend API health is live; database-backed features and external integrations show honest unavailable states.'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => loadDashboard(true)}
          disabled={refreshing}
          className="inline-flex items-center gap-2 self-start rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 transition-colors hover:border-slate-600 hover:bg-slate-800 disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Refreshing...' : 'Refresh Status'}
        </button>
      </div>

      {error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      ) : null}

      {/* Core Platform Health Strip */}
      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5 text-sm font-medium text-slate-300">
              <Server className="h-4 w-4 text-sky-400" />
              Backend API
            </div>
            <StatusBadge
              status={backendHealth?.status === 'healthy' ? 'healthy' : 'unhealthy'}
              label={backendHealth?.status === 'healthy' ? 'Healthy' : 'Unreachable'}
            />
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {backendHealth?.uptime_seconds !== undefined
              ? `Environment: ${backendHealth.environment} · Uptime: ${backendHealth.uptime_seconds}s`
              : 'Unable to retrieve backend runtime status. Start FastAPI on port 8000.'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5 text-sm font-medium text-slate-300">
              <Database className="h-4 w-4 text-sky-400" />
              PostgreSQL Database
            </div>
            <StatusBadge
              status={
                dbHealth?.connected
                  ? 'healthy'
                  : dbHealth?.database_mode === 'postponed'
                  ? 'not_configured'
                  : 'unhealthy'
              }
              label={
                dbHealth?.connected
                  ? 'Connected'
                  : dbHealth?.database_mode === 'postponed'
                  ? authRequired ? 'Postponed' : 'Disabled'
                  : 'Disconnected'
              }
            />
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {dbHealth?.connected
              ? 'Live SELECT 1 connectivity check succeeded.'
              : dbHealth?.database_mode === 'postponed'
              ? 'Database persistence is currently turned off in preview mode.'
              : `Database unavailable (${dbHealth?.error || 'Connection error'}).`}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5 text-sm font-medium text-slate-300">
              <GitBranch className="h-4 w-4 text-sky-400" />
              Saved Integration Configs
            </div>
            <span className="text-lg font-semibold text-white">
              {authRequired && overview ? overview.total_configured_integrations : '—'}
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {authRequired
              ? 'Non-secret metadata records stored in PostgreSQL.'
              : 'Preview mode — persistence requires PostgreSQL.'}{' '}
            <Link to="/integrations" className="text-sky-400 hover:text-sky-300">
              View Integrations
            </Link>
          </p>
        </div>
      </section>

      {/* 7 Overview Cards (Strict zero fake statistics) */}
      <section>
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Lifecycle Metrics & Integration Status
        </h3>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            title="Total Deployments"
            icon={Rocket}
            metric={overview?.total_deployments}
            actionLabel="View Deployments"
            actionTo="/deployments"
          />
          <MetricCard
            title="Successful Deployments"
            icon={CheckCircle2}
            metric={overview?.successful_deployments}
            actionLabel="View Deployments"
            actionTo="/deployments"
          />
          <MetricCard
            title="Failed Deployments"
            icon={XCircle}
            metric={overview?.failed_deployments}
            actionLabel="View Deployments"
            actionTo="/deployments"
          />
          <MetricCard
            title="Running Containers"
            icon={Box}
            metric={overview?.running_containers}
            actionLabel="View Docker"
            actionTo="/docker"
          />
          <MetricCard
            title="Jenkins Status"
            icon={GitBranch}
            metric={overview?.jenkins_status}
            actionLabel="View Jenkins"
            actionTo="/jenkins"
          />
          <MetricCard
            title="AWS Connection Status"
            icon={Cloud}
            metric={overview?.aws_connection_status}
            actionLabel="View AWS"
            actionTo="/aws"
          />
          <MetricCard
            title="Monitoring Status"
            icon={Activity}
            metric={overview?.monitoring_status}
            actionLabel="View Monitoring"
            actionTo="/monitoring"
          />
        </div>
      </section>

      {/* Bottom grid: Integration states + real activities */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">
              Integration Connection States
            </h3>
            <Link
              to="/integrations"
              className="text-xs font-medium text-sky-400 hover:text-sky-300"
            >
              Configure Integration
            </Link>
          </div>
          <div className="mt-4 divide-y divide-slate-800/80">
            {(overview?.integrations || []).map((item) => (
              <div
                key={item.integration_type}
                className="flex items-center justify-between gap-3 py-3 text-sm"
              >
                <div className="min-w-0">
                  <p className="font-medium text-slate-200">{item.display_name}</p>
                  <p className="truncate text-xs text-slate-500">
                    {item.configured
                      ? item.endpoint_url || 'Metadata saved (no endpoint URL)'
                      : `Not configured · Planned ${item.planned_phase}`}
                  </p>
                </div>
                <StatusBadge
                  status={item.connection_status}
                  label={item.connection_status === 'connected' ? 'Connected' : 'Not Connected'}
                />
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-sky-400" />
            <h3 className="text-sm font-semibold text-white">Recent Activity</h3>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {authRequired
              ? 'Showing real persisted records from PostgreSQL only.'
              : 'Activity persistence is disabled while running without PostgreSQL.'}
          </p>

          {activities.length === 0 ? (
            <div className="mt-6 rounded-lg border border-dashed border-slate-800 bg-slate-950/60 px-4 py-8 text-center text-xs text-slate-400">
              {authRequired
                ? 'No activity records found yet.'
                : 'No activity records available in database-free preview mode.'}
            </div>
          ) : (
            <ul className="mt-4 space-y-2.5">
              {activities.map((activity) => (
                <li
                  key={activity.id}
                  className="rounded-lg border border-slate-800/80 bg-slate-950/60 px-3.5 py-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-medium text-slate-200">
                      {activity.description}
                    </p>
                    <StatusBadge status={activity.status} />
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
                    <span className="font-mono">{activity.activity_type}</span>
                    <span>{formatTimestamp(activity.created_at)}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
