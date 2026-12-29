import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  RefreshCw,
  Search,
  Terminal,
} from 'lucide-react';
import StatusBadge from '../components/StatusBadge';
import {
  getLokiConfig,
  queryLokiLogs,
  saveLokiConfig,
  testLoki,
} from '../services/platformService';
import { extractErrorMessage, formatTimestamp } from '../utils/format';

export default function LogsPage() {
  const [config, setConfig] = useState(null);
  const [urlInput, setUrlInput] = useState('');
  const [logql, setLogql] = useState('{job=~".+"}');
  const [minutes, setMinutes] = useState(60);
  const [limit, setLimit] = useState(100);
  const [entries, setEntries] = useState([]);
  const [polling, setPolling] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadConfig = useCallback(async () => {
    try {
      const res = await getLokiConfig();
      setConfig(res.config);
      setUrlInput(res.config?.url || '');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load Loki configuration.'));
    }
  }, []);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const runQuery = useCallback(async () => {
    setBusy(true);
    setError('');
    try {
      const res = await queryLokiLogs(logql, Number(minutes), Number(limit));
      setEntries(res.entries || []);
      setConfig((prev) => (prev ? { ...prev, status: 'connected' } : prev));
    } catch (err) {
      setEntries([]);
      setConfig((prev) => (prev ? { ...prev, status: 'disconnected' } : prev));
      setError(extractErrorMessage(err, 'Loki log query failed.'));
    } finally {
      setBusy(false);
    }
  }, [logql, minutes, limit]);

  useEffect(() => {
    if (!polling) return undefined;
    const timer = window.setInterval(runQuery, 10000);
    return () => window.clearInterval(timer);
  }, [polling, runQuery]);

  async function handleConnect() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (urlInput.trim()) await saveLokiConfig(urlInput.trim());
      await testLoki();
      setConfig((prev) => (prev ? { ...prev, status: 'connected' } : prev));
      setMessage('Connected to Grafana Loki.');
    } catch (err) {
      setConfig((prev) => (prev ? { ...prev, status: 'disconnected' } : prev));
      setError(extractErrorMessage(err, 'Loki connection test failed.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-lg font-semibold text-white">Centralized Logs</h2>
            <StatusBadge status={config?.status || 'not_configured'} />
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Search bounded LogQL streams from Grafana Loki with time-range filtering and optional polling.
          </p>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
          <input type="checkbox" checked={polling} onChange={(e) => setPolling(e.target.checked)} className="rounded border-slate-700 bg-slate-900" />
          Auto-poll (10s)
        </label>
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

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
        <div className="flex flex-col gap-2 sm:flex-row">
          <input value={urlInput} onChange={(e) => setUrlInput(e.target.value)} placeholder="http://localhost:3100" className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
          <button type="button" disabled={busy} onClick={handleConnect} className="rounded-lg border border-sky-500/40 bg-sky-600/20 px-4 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-600/30">
            Save &amp; Test Loki
          </button>
        </div>

        <div className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-6">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input value={logql} onChange={(e) => setLogql(e.target.value)} placeholder='{service="api"}' className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 font-mono text-xs text-white" />
          </div>
          <select value={minutes} onChange={(e) => setMinutes(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white md:col-span-2">
            <option value={15}>Last 15m</option>
            <option value={60}>Last 1h</option>
            <option value={360}>Last 6h</option>
            <option value={1440}>Last 24h</option>
          </select>
          <select value={limit} onChange={(e) => setLimit(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white md:col-span-2">
            <option value={50}>Limit 50</option>
            <option value={100}>Limit 100</option>
            <option value={250}>Limit 250</option>
            <option value={500}>Limit 500</option>
          </select>
          <button type="button" disabled={busy || !config?.url} onClick={runQuery} className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50 md:col-span-2">
            <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
            Query Logs
          </button>
        </div>
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Terminal className="h-4 w-4 text-sky-400" />
            Log Stream ({entries.length})
          </h3>
        </div>
        {entries.length === 0 ? (
          <div className="mt-4 flex min-h-[240px] flex-col items-center justify-center rounded-lg border border-dashed border-slate-800 bg-slate-950 p-6 text-center">
            <FileText className="h-8 w-8 text-slate-700" />
            <p className="mt-3 text-sm font-medium text-slate-300">No centralized logs returned</p>
            <p className="mt-1 text-xs text-slate-500">Connect Grafana Loki and run a LogQL query above.</p>
          </div>
        ) : (
          <div className="mt-4 max-h-[420px] overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px]">
            {entries.map((e, idx) => (
              <div key={idx} className="border-b border-slate-900 py-1.5">
                <span className="text-slate-500">{formatTimestamp(e.timestamp)}</span>{' '}
                <span className="text-sky-400">{JSON.stringify(e.labels)}</span>{' '}
                <span className="text-slate-200">{e.line}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
