import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertCircle,
  BarChart3,
  Bell,
  Box,
  CheckCircle2,
  Cloud,
  FileText,
  GitBranch,
  Github,
  Info,
  X,
} from 'lucide-react';
import LoadingSpinner from '../components/LoadingSpinner';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import {
  listIntegrations,
  saveIntegration,
} from '../services/integrationService';
import {
  listRuntimeConfigs,
  updateRuntimeConfig,
} from '../services/platformService';
import { extractErrorMessage } from '../utils/format';

const SERVICE_CATALOG = [
  { type: 'jenkins', name: 'Jenkins', icon: GitBranch, description: 'Jenkins REST API for jobs, builds, queue polling, and console logs.', hasSecret: true, hasUsername: true, placeholder: 'https://jenkins.example.internal' },
  { type: 'docker', name: 'Docker', icon: Box, description: 'Docker Engine API host (local socket/npipe or TLS — port 2375 blocked).', hasSecret: false, placeholder: 'npipe:////./pipe/docker_engine' },
  { type: 'aws', name: 'AWS', icon: Cloud, description: 'Boto3 EC2 & Amazon ECR using IAM role, env vars, or local shared profile.', isAws: true, placeholder: 'ap-south-1' },
  { type: 'github', name: 'GitHub', icon: Github, description: 'Read-only GitHub REST API for repositories, branches, and commits.', hasSecret: true, placeholder: 'https://api.github.com' },
  { type: 'prometheus', name: 'Prometheus', icon: Activity, description: 'Prometheus HTTP API for CPU, memory, disk, network, and target health.', hasSecret: false, placeholder: 'http://localhost:9090' },
  { type: 'grafana', name: 'Grafana', icon: BarChart3, description: 'Grafana API for dashboard discovery and links.', hasSecret: true, placeholder: 'http://localhost:3000' },
  { type: 'alertmanager', name: 'Alertmanager', icon: Bell, description: 'Alertmanager v2 API for active alerts and severities.', hasSecret: false, placeholder: 'http://localhost:9093' },
  { type: 'loki', name: 'Grafana Loki', icon: FileText, description: 'Loki HTTP API for bounded LogQL centralized log queries.', hasSecret: false, placeholder: 'http://localhost:3100' },
];

export default function IntegrationsPage() {
  const { authRequired } = useAuth();
  const [runtimeConfigs, setRuntimeConfigs] = useState({});
  const [storageNotice, setStorageNotice] = useState('');
  const [loading, setLoading] = useState(true);
  const [activeService, setActiveService] = useState(null);
  const [formState, setFormState] = useState({ url: '', username: '', region: 'ap-south-1', profile: '', secret: '' });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadAll = useCallback(async () => {
    setError('');
    try {
      if (authRequired) {
        const dbList = await listIntegrations();
        const mapped = {};
        for (const item of dbList) {
          mapped[item.integration_type] = {
            service: item.integration_type,
            url: item.endpoint_url,
            status: item.connection_status,
            has_secret: Boolean(item.credential_reference),
          };
        }
        setRuntimeConfigs(mapped);
        setStorageNotice('');
      } else {
        const res = await listRuntimeConfigs();
        const mapped = {};
        for (const item of res.configs || []) {
          mapped[item.service] = item;
        }
        setRuntimeConfigs(mapped);
        setStorageNotice(res.storage?.notice || '');
      }
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load integration configurations.'));
    } finally {
      setLoading(false);
    }
  }, [authRequired]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  function openModal(service) {
    const existing = runtimeConfigs[service.type] || {};
    setActiveService(service);
    setError('');
    setSuccess('');
    setFormState({
      url: existing.url || '',
      username: existing.username || '',
      region: existing.region || 'ap-south-1',
      profile: existing.profile || '',
      secret: '',
    });
  }

  async function handleSave(e) {
    e.preventDefault();
    if (!activeService) return;
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      if (authRequired) {
        await saveIntegration({
          integration_type: activeService.type,
          connection_name: `${activeService.name} Primary`,
          endpoint_url: formState.url.trim() || null,
          credential_reference: null,
        });
      } else {
        await updateRuntimeConfig(activeService.type, {
          url: activeService.isAws ? undefined : formState.url.trim() || undefined,
          username: activeService.hasUsername ? formState.username.trim() : undefined,
          region: activeService.isAws ? formState.region.trim() : undefined,
          profile: activeService.isAws ? formState.profile.trim() : undefined,
          secret: activeService.hasSecret && formState.secret ? formState.secret : undefined,
        });
      }
      setFormState((prev) => ({ ...prev, secret: '' }));
      await loadAll();
      setSuccess(`Saved configuration for ${activeService.name}.`);
      setActiveService(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to save configuration.'));
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingSpinner label="Loading integration configurations..." />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white">Integrations</h2>
        <p className="mt-1 text-sm text-slate-400">
          Configure all DevOpsPilot backend integrations cleanly. Secrets remain strictly inside the backend runtime and are never returned to the browser.
        </p>
      </div>

      {storageNotice ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/25 bg-amber-500/10 p-3.5 text-xs text-amber-200">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <span>{storageNotice}</span>
        </div>
      ) : null}

      {error ? (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      ) : null}

      {success ? (
        <div className="flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs text-emerald-200">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
          <span>{success}</span>
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {SERVICE_CATALOG.map((service) => {
          const Icon = service.icon;
          const record = runtimeConfigs[service.type];
          return (
            <article key={service.type} className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-700/80 bg-slate-950 text-sky-400">
                      <Icon className="h-4 w-4" />
                    </div>
                    <h3 className="text-sm font-semibold text-white">{service.name}</h3>
                  </div>
                  <StatusBadge status={record?.status || 'not_configured'} />
                </div>
                <p className="mt-2.5 text-xs leading-relaxed text-slate-400">{service.description}</p>
                <dl className="mt-3 space-y-1 rounded border border-slate-800 bg-slate-950/70 p-2.5 text-[11px]">
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-500">{service.isAws ? 'Region' : 'Endpoint'}</dt>
                    <dd className="truncate font-mono text-slate-300">
                      {service.isAws ? record?.region || 'Not set' : record?.url || 'Not set'}
                    </dd>
                  </div>
                  {service.hasSecret ? (
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Token</dt>
                      <dd className="text-slate-300">{record?.has_secret ? 'Configured (hidden)' : 'Not set'}</dd>
                    </div>
                  ) : null}
                </dl>
              </div>
              <button
                type="button"
                onClick={() => openModal(service)}
                className="mt-3 w-full rounded-lg bg-sky-600 py-2 text-xs font-medium text-white hover:bg-sky-500"
              >
                Configure
              </button>
            </article>
          );
        })}
      </div>

      {activeService ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm" role="dialog" aria-modal="true">
          <div className="w-full max-w-md rounded-xl border border-slate-700 bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-sm font-semibold text-white">Configure {activeService.name}</h3>
              <button type="button" onClick={() => setActiveService(null)} aria-label="Close modal" className="text-slate-400 hover:text-white"><X className="h-4 w-4" /></button>
            </div>
            <form onSubmit={handleSave} className="mt-4 space-y-3">
              {activeService.isAws ? (
                <>
                  <div>
                    <label className="mb-1 block text-xs text-slate-300">AWS Region</label>
                    <input value={formState.region} onChange={(e) => setFormState((p) => ({ ...p, region: e.target.value }))} className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-slate-300">Shared Profile (optional)</label>
                    <input value={formState.profile} onChange={(e) => setFormState((p) => ({ ...p, profile: e.target.value }))} className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
                  </div>
                </>
              ) : (
                <div>
                  <label className="mb-1 block text-xs text-slate-300">Endpoint URL</label>
                  <input value={formState.url} onChange={(e) => setFormState((p) => ({ ...p, url: e.target.value }))} placeholder={activeService.placeholder} className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
                </div>
              )}
              {activeService.hasUsername ? (
                <div>
                  <label className="mb-1 block text-xs text-slate-300">Username</label>
                  <input value={formState.username} onChange={(e) => setFormState((p) => ({ ...p, username: e.target.value }))} className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white" />
                </div>
              ) : null}
              {activeService.hasSecret ? (
                <div>
                  <label className="mb-1 block text-xs text-slate-300">API Token (backend memory only)</label>
                  <input type="password" value={formState.secret} onChange={(e) => setFormState((p) => ({ ...p, secret: e.target.value }))} placeholder="Leave blank to keep existing" className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
                </div>
              ) : null}
              <div className="flex justify-end gap-2 border-t border-slate-800 pt-3">
                <button type="button" onClick={() => setActiveService(null)} className="rounded border border-slate-700 px-3 py-1.5 text-xs text-slate-300">Cancel</button>
                <button type="submit" disabled={saving} className="rounded bg-sky-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50">
                  {saving ? 'Saving...' : 'Save Configuration'}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}
