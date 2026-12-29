import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertCircle,
  BarChart3,
  Bell,
  CheckCircle2,
  ExternalLink,
  HeartPulse,
  RefreshCw,
} from 'lucide-react';
import MiniLineChart from '../components/MiniLineChart';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { fetchBackendHealth, fetchDatabaseHealth } from '../services/healthService';
import {
  getMonitoringConfigs,
  getPrometheusMetrics,
  getPrometheusRange,
  listAlerts,
  listGrafanaDashboards,
  saveAlertmanagerConfig,
  saveGrafanaConfig,
  savePrometheusConfig,
  testAlertmanager,
  testGrafana,
  testPrometheus,
} from '../services/platformService';
import { extractErrorMessage } from '../utils/format';

export default function MonitoringPage() {
  const { authRequired } = useAuth();
  const [configs, setConfigs] = useState({});
  const [promUrl, setPromUrl] = useState('');
  const [grafUrl, setGrafUrl] = useState('');
  const [grafToken, setGrafToken] = useState('');
  const [amUrl, setAmUrl] = useState('');

  const [metrics, setMetrics] = useState(null);
  const [cpuSeries, setCpuSeries] = useState([]);
  const [memSeries, setMemSeries] = useState([]);
  const [diskSeries, setDiskSeries] = useState([]);
  const [dashboards, setDashboards] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [backendHealth, setBackendHealth] = useState(null);
  const [dbHealth, setDbHealth] = useState(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadInitial = useCallback(async () => {
    try {
      const cfg = await getMonitoringConfigs();
      setConfigs(cfg);
      setPromUrl(cfg.prometheus?.url || '');
      setGrafUrl(cfg.grafana?.url || '');
      setAmUrl(cfg.alertmanager?.url || '');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load monitoring configuration.'));
    }

    try {
      setBackendHealth(await fetchBackendHealth());
    } catch {
      setBackendHealth({ status: 'unhealthy' });
    }

    if (!authRequired) {
      setDbHealth({ status: 'not_configured', connected: false, database_mode: 'postponed' });
    } else {
      try {
        setDbHealth(await fetchDatabaseHealth());
      } catch {
        setDbHealth({ status: 'unhealthy', connected: false });
      }
    }
  }, [authRequired]);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  async function refreshPrometheus() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (promUrl.trim()) await savePrometheusConfig(promUrl.trim());
      const info = await testPrometheus();
      const [summary, cpu, mem, disk] = await Promise.all([
        getPrometheusMetrics(),
        getPrometheusRange('cpu_percent', 60),
        getPrometheusRange('memory_percent', 60),
        getPrometheusRange('disk_percent', 60),
      ]);
      setMetrics(summary.metrics);
      setCpuSeries(cpu.series?.[0]?.points || []);
      setMemSeries(mem.series?.[0]?.points || []);
      setDiskSeries(disk.series?.[0]?.points || []);
      setConfigs((prev) => ({ ...prev, prometheus: { ...prev.prometheus, status: 'connected' } }));
      setMessage(`Prometheus connected (${info.up_targets}/${info.active_targets} targets up).`);
    } catch (err) {
      setMetrics(null);
      setCpuSeries([]);
      setMemSeries([]);
      setDiskSeries([]);
      setConfigs((prev) => ({ ...prev, prometheus: { ...prev.prometheus, status: 'disconnected' } }));
      setError(extractErrorMessage(err, 'Prometheus query failed.'));
    } finally {
      setBusy(false);
    }
  }

  async function refreshGrafana() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (grafUrl.trim()) {
        await saveGrafanaConfig({ url: grafUrl.trim(), token: grafToken || null });
        setGrafToken('');
      }
      const info = await testGrafana();
      const dRes = await listGrafanaDashboards();
      setDashboards(dRes.dashboards || []);
      setConfigs((prev) => ({ ...prev, grafana: { ...prev.grafana, status: 'connected' } }));
      setMessage(`Grafana ${info.version || ''} connected (${dRes.count} dashboards).`);
    } catch (err) {
      setDashboards([]);
      setConfigs((prev) => ({ ...prev, grafana: { ...prev.grafana, status: 'disconnected' } }));
      setError(extractErrorMessage(err, 'Grafana query failed.'));
    } finally {
      setBusy(false);
    }
  }

  async function refreshAlerts() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (amUrl.trim()) await saveAlertmanagerConfig(amUrl.trim());
      await testAlertmanager();
      const aRes = await listAlerts();
      setAlerts(aRes.alerts || []);
      setConfigs((prev) => ({ ...prev, alertmanager: { ...prev.alertmanager, status: 'connected' } }));
      setMessage(`Alertmanager connected (${aRes.count} active alerts).`);
    } catch (err) {
      setAlerts([]);
      setConfigs((prev) => ({ ...prev, alertmanager: { ...prev.alertmanager, status: 'disconnected' } }));
      setError(extractErrorMessage(err, 'Alertmanager query failed.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white">Monitoring</h2>
        <p className="mt-1 text-xs text-slate-400">
          Live Prometheus HTTP API metrics, Grafana dashboard discovery, Alertmanager active alerts,
          and real DevOpsPilot application health. Zero fabricated charts or numbers.
        </p>
      </div>

      {error ? (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      ) : null}
      {message ? (
        <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
          <span>{message}</span>
        </div>
      ) : null}

      {/* Application Health + Connection Controls */}
      <section className="grid gap-4 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-white"><HeartPulse className="h-4 w-4 text-sky-400" /> App Health</span>
            <button type="button" onClick={loadInitial} aria-label="Refresh app health" className="text-slate-400 hover:text-white"><RefreshCw className="h-3.5 w-3.5" /></button>
          </div>
          <div className="flex justify-between text-xs"><span className="text-slate-400">Backend</span><StatusBadge status={backendHealth?.status === 'healthy' ? 'healthy' : 'unhealthy'} /></div>
          <div className="flex justify-between text-xs"><span className="text-slate-400">Database</span><StatusBadge status={dbHealth?.connected ? 'healthy' : dbHealth?.database_mode === 'postponed' ? 'not_configured' : 'unhealthy'} label={dbHealth?.connected ? 'Connected' : dbHealth?.database_mode === 'postponed' ? 'Disabled' : 'Disconnected'} /></div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-white"><Activity className="h-4 w-4 text-sky-400" /> Prometheus</span>
            <StatusBadge status={configs.prometheus?.status || 'not_configured'} />
          </div>
          <input value={promUrl} onChange={(e) => setPromUrl(e.target.value)} placeholder="http://localhost:9090" className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-[11px] text-white" />
          <button type="button" disabled={busy} onClick={refreshPrometheus} className="w-full rounded bg-sky-600 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50">Test &amp; Query</button>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-white"><BarChart3 className="h-4 w-4 text-sky-400" /> Grafana</span>
            <StatusBadge status={configs.grafana?.status || 'not_configured'} />
          </div>
          <input value={grafUrl} onChange={(e) => setGrafUrl(e.target.value)} placeholder="http://localhost:3000" className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-[11px] text-white" />
          <input type="password" value={grafToken} onChange={(e) => setGrafToken(e.target.value)} placeholder={configs.grafana?.has_secret ? 'Token saved (blank to keep)' : 'Service account token'} className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-[11px] text-white" />
          <button type="button" disabled={busy} onClick={refreshGrafana} className="w-full rounded bg-sky-600 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50">Test &amp; List Dashboards</button>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-white"><Bell className="h-4 w-4 text-sky-400" /> Alertmanager</span>
            <StatusBadge status={configs.alertmanager?.status || 'not_configured'} />
          </div>
          <input value={amUrl} onChange={(e) => setAmUrl(e.target.value)} placeholder="http://localhost:9093" className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-[11px] text-white" />
          <button type="button" disabled={busy} onClick={refreshAlerts} className="w-full rounded bg-sky-600 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50">Test &amp; Refresh Alerts</button>
        </div>
      </section>

      {/* Real Metric Charts */}
      <section className="grid gap-4 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="mb-2 text-sm font-semibold text-white">CPU Utilization</h3>
          <MiniLineChart points={cpuSeries} unit="%" color="#38bdf8" emptyLabel="Not Connected — query Prometheus to load real CPU metrics" />
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="mb-2 text-sm font-semibold text-white">Memory Utilization</h3>
          <MiniLineChart points={memSeries} unit="%" color="#34d399" emptyLabel="Not Connected — query Prometheus to load real memory metrics" />
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="mb-2 text-sm font-semibold text-white">Disk Utilization</h3>
          <MiniLineChart points={diskSeries} unit="%" color="#fbbf24" emptyLabel="Not Connected — query Prometheus to load real disk metrics" />
        </div>
      </section>

      {metrics ? (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 text-xs">
          <h3 className="text-sm font-semibold text-white">Instance Availability (`up`)</h3>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            {(metrics.instance_up || []).map((item, idx) => (
              <div key={idx} className="flex items-center justify-between rounded border border-slate-800 bg-slate-950 px-3 py-2">
                <span className="truncate font-mono text-slate-300">{item.metric?.instance || item.metric?.job || 'target'}</span>
                <StatusBadge status={item.value === 1 ? 'healthy' : 'unhealthy'} label={item.value === 1 ? 'Up' : 'Down'} />
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {/* Grafana Dashboards & Alertmanager Alerts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-white">Grafana Dashboards ({dashboards.length})</h3>
          <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
            {dashboards.map((d) => (
              <li key={d.uid} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-medium text-slate-200">{d.title}</p>
                  <p className="text-[11px] text-slate-500">{d.folder_title}</p>
                </div>
                {d.url ? (
                  <a href={d.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sky-400 hover:text-sky-300">
                    Open <ExternalLink className="h-3 w-3" />
                  </a>
                ) : null}
              </li>
            ))}
            {dashboards.length === 0 ? <li className="py-6 text-center text-slate-500">No Grafana dashboards loaded yet.</li> : null}
          </ul>
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-white">Active Alerts ({alerts.length})</h3>
          <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
            {alerts.map((a) => (
              <li key={a.fingerprint || a.name} className="py-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-200">{a.name}</span>
                  <StatusBadge status={a.severity === 'critical' ? 'failed' : 'warning'} label={a.severity} />
                </div>
                <p className="mt-1 text-[11px] text-slate-400">{a.summary || a.description}</p>
              </li>
            ))}
            {alerts.length === 0 ? <li className="py-6 text-center text-slate-500">No active Alertmanager alerts loaded.</li> : null}
          </ul>
        </section>
      </div>
    </div>
  );
}
