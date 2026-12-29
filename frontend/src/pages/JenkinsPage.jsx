import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  GitBranch,
  History,
  List,
  Play,
  RefreshCw,
  Search,
  Terminal,
} from 'lucide-react';
import StatusBadge from '../components/StatusBadge';
import {
  getJenkinsBuild,
  getJenkinsConfig,
  getJenkinsConsole,
  getJenkinsJob,
  listJenkinsJobs,
  pollJenkinsQueue,
  saveJenkinsConfig,
  testJenkins,
  triggerJenkinsBuild,
} from '../services/platformService';
import { extractErrorMessage, formatTimestamp } from '../utils/format';

export default function JenkinsPage() {
  const [config, setConfig] = useState(null);
  const [storageNotice, setStorageNotice] = useState('');
  const [form, setForm] = useState({ url: '', username: '', api_token: '' });
  const [serverInfo, setServerInfo] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [search, setSearch] = useState('');
  const [selectedJob, setSelectedJob] = useState(null);
  const [paramValues, setParamValues] = useState({});
  const [selectedBuild, setSelectedBuild] = useState(null);
  const [consoleText, setConsoleText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadConfig = useCallback(async () => {
    try {
      const data = await getJenkinsConfig();
      setConfig(data.config);
      setStorageNotice(data.storage?.notice || '');
      setForm({
        url: data.config?.url || '',
        username: data.config?.username || '',
        api_token: '',
      });
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load Jenkins config.'));
    }
  }, []);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  async function handleSaveConfig(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const res = await saveJenkinsConfig({
        url: form.url.trim(),
        username: form.username.trim(),
        api_token: form.api_token || null,
      });
      setConfig(res.config);
      setForm((prev) => ({ ...prev, api_token: '' }));
      setMessage('Jenkins configuration saved in backend memory (API token masked).');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to save Jenkins configuration.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleTestAndRefresh() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const info = await testJenkins();
      setServerInfo(info);
      setConfig((prev) => (prev ? { ...prev, status: 'connected' } : prev));
      const jobRes = await listJenkinsJobs();
      setJobs(jobRes.jobs || []);
      setMessage(`Connected to Jenkins ${info.jenkins_version || ''} (${jobRes.count} jobs).`);
    } catch (err) {
      setServerInfo(null);
      setJobs([]);
      setConfig((prev) => (prev ? { ...prev, status: 'disconnected' } : prev));
      setError(extractErrorMessage(err, 'Jenkins connection failed.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleSelectJob(jobName) {
    setBusy(true);
    setError('');
    setSelectedBuild(null);
    setConsoleText('');
    try {
      const details = await getJenkinsJob(jobName);
      setSelectedJob(details);
      const defaults = {};
      for (const p of details.parameters || []) {
        defaults[p.name] = p.default !== undefined && p.default !== null ? String(p.default) : '';
      }
      setParamValues(defaults);
    } catch (err) {
      setError(extractErrorMessage(err, `Failed to load details for ${jobName}.`));
    } finally {
      setBusy(false);
    }
  }

  async function handleBuildNow() {
    if (!selectedJob) return;
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const hasParams = (selectedJob.parameters || []).length > 0;
      const trig = await triggerJenkinsBuild(selectedJob.name, hasParams ? paramValues : null);
      let statusNote = `Triggered build for '${selectedJob.name}'.`;
      if (trig.queue_id) {
        const polled = await pollJenkinsQueue(trig.queue_id);
        if (polled.build_number) {
          statusNote = `Build #${polled.build_number} started for '${selectedJob.name}'.`;
        } else {
          statusNote = `Build queued (item #${trig.queue_id}, status: ${polled.status}).`;
        }
      }
      setMessage(statusNote);
      await handleSelectJob(selectedJob.name);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to trigger Jenkins build.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleInspectBuild(buildNumber) {
    if (!selectedJob) return;
    setBusy(true);
    setError('');
    try {
      const [detail, consoleRes] = await Promise.all([
        getJenkinsBuild(selectedJob.name, buildNumber),
        getJenkinsConsole(selectedJob.name, buildNumber),
      ]);
      setSelectedBuild(detail);
      setConsoleText(consoleRes.text || '(No console output returned yet.)');
    } catch (err) {
      setError(extractErrorMessage(err, `Failed to load build #${buildNumber}.`));
    } finally {
      setBusy(false);
    }
  }

  const filteredJobs = jobs.filter((j) =>
    (j.name || '').toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-lg font-semibold text-white">Jenkins Management</h2>
            <StatusBadge status={config?.status || 'not_configured'} />
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Real Jenkins REST API integration with CSRF crumb handling, queue polling,
            parameterized builds, pipeline stages, and console log inspection.
          </p>
        </div>
        <button
          type="button"
          onClick={handleTestAndRefresh}
          disabled={busy || !config?.url}
          className="inline-flex items-center gap-2 self-start rounded-lg bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
          Test & Refresh Jobs
        </button>
      </div>

      {storageNotice ? (
        <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 px-3.5 py-2.5 text-xs text-amber-200/90">
          {storageNotice}
        </div>
      ) : null}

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

      {/* Configuration Form */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="text-sm font-semibold text-white">Jenkins Connection Configuration</h3>
        <form onSubmit={handleSaveConfig} className="mt-4 grid gap-4 md:grid-cols-3">
          <div>
            <label htmlFor="jk-url" className="mb-1 block text-xs text-slate-400">Jenkins URL</label>
            <input
              id="jk-url"
              type="url"
              required
              value={form.url}
              onChange={(e) => setForm((p) => ({ ...p, url: e.target.value }))}
              placeholder="https://jenkins.example.com"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white focus:border-sky-500 focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="jk-user" className="mb-1 block text-xs text-slate-400">Username</label>
            <input
              id="jk-user"
              type="text"
              value={form.username}
              onChange={(e) => setForm((p) => ({ ...p, username: e.target.value }))}
              placeholder="ci-service-user"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-sky-500 focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="jk-token" className="mb-1 block text-xs text-slate-400">
              API Token {config?.has_secret ? '(Stored in backend memory)' : '(Backend-only)'}
            </label>
            <input
              id="jk-token"
              type="password"
              value={form.api_token}
              onChange={(e) => setForm((p) => ({ ...p, api_token: e.target.value }))}
              placeholder={config?.has_secret ? 'Leave blank to keep existing' : 'Enter Jenkins API token'}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white focus:border-sky-500 focus:outline-none"
            />
          </div>
          <div className="md:col-span-3 flex items-center justify-between gap-3">
            <span className="text-[11px] text-slate-500">
              API tokens are never returned in API responses or stored in browser storage.
            </span>
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg border border-sky-500/40 bg-sky-600/20 px-4 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-600/30 disabled:opacity-50"
            >
              Save Config
            </button>
          </div>
        </form>

        {serverInfo ? (
          <div className="mt-4 grid gap-3 border-t border-slate-800 pt-4 text-xs sm:grid-cols-4">
            <div><span className="text-slate-500">Version:</span> <span className="font-mono text-slate-200">{serverInfo.jenkins_version || 'Unknown'}</span></div>
            <div><span className="text-slate-500">Node:</span> <span className="text-slate-200">{serverInfo.node_name}</span></div>
            <div><span className="text-slate-500">Executors:</span> <span className="text-slate-200">{serverInfo.num_executors ?? '—'}</span></div>
            <div><span className="text-slate-500">Mode:</span> <span className="text-slate-200">{serverInfo.mode || '—'}</span></div>
          </div>
        ) : null}
      </section>

      {/* Jobs & Selected Job Details */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
              <List className="h-4 w-4 text-sky-400" />
              Jobs ({filteredJobs.length})
            </h3>
            <div className="relative w-40">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search jobs..."
                className="w-full rounded border border-slate-700 bg-slate-950 py-1 pl-8 pr-2 text-xs text-white focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          {filteredJobs.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-800 bg-slate-950/60 py-10 text-center text-xs text-slate-500">
              No Jenkins jobs loaded. Configure your server and click <strong>Test &amp; Refresh Jobs</strong>.
            </div>
          ) : (
            <ul className="mt-4 divide-y divide-slate-800/80">
              {filteredJobs.map((job) => (
                <li key={job.name} className="flex items-center justify-between gap-3 py-2.5">
                  <button
                    type="button"
                    onClick={() => handleSelectJob(job.name)}
                    className="min-w-0 text-left hover:text-sky-300"
                  >
                    <p className="truncate text-sm font-medium text-slate-200">{job.name}</p>
                    <p className="text-[11px] text-slate-500">
                      {job.last_build ? `Last build #${job.last_build.number}` : 'No builds yet'}
                    </p>
                  </button>
                  <StatusBadge
                    status={
                      job.last_build?.result === 'SUCCESS'
                        ? 'success'
                        : job.last_build?.result === 'FAILURE'
                        ? 'failed'
                        : 'data_unavailable'
                    }
                    label={job.last_build?.result || 'No builds'}
                  />
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="space-y-4 lg:col-span-7">
          {!selectedJob ? (
            <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-10 text-center text-xs text-slate-500">
              <GitBranch className="mx-auto mb-2 h-6 w-6 text-slate-700" />
              Select a Jenkins job to inspect parameters, recent builds, Git info, and trigger builds.
            </div>
          ) : (
            <>
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h3 className="text-base font-semibold text-white">{selectedJob.name}</h3>
                    {selectedJob.description ? (
                      <p className="mt-1 text-xs text-slate-400">{selectedJob.description}</p>
                    ) : null}
                    {selectedJob.git ? (
                      <p className="mt-1.5 font-mono text-[11px] text-sky-300">
                        {selectedJob.git.repositories?.[0]} · {selectedJob.git.branches?.join(', ')} ·{' '}
                        {selectedJob.git.commit_sha?.slice(0, 8)}
                      </p>
                    ) : null}
                  </div>
                  <button
                    type="button"
                    onClick={handleBuildNow}
                    disabled={busy || !selectedJob.buildable}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Build Now
                  </button>
                </div>

                {(selectedJob.parameters || []).length > 0 ? (
                  <div className="mt-4 grid gap-3 border-t border-slate-800 pt-4 sm:grid-cols-2">
                    {selectedJob.parameters.map((param) => (
                      <div key={param.name}>
                        <label className="mb-1 block text-xs font-medium text-slate-300">
                          {param.name}
                        </label>
                        {param.choices ? (
                          <select
                            value={paramValues[param.name] || ''}
                            onChange={(e) =>
                              setParamValues((prev) => ({ ...prev, [param.name]: e.target.value }))
                            }
                            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                          >
                            {param.choices.map((c) => (
                              <option key={c} value={c}>{c}</option>
                            ))}
                          </select>
                        ) : (
                          <input
                            type="text"
                            value={paramValues[param.name] || ''}
                            onChange={(e) =>
                              setParamValues((prev) => ({ ...prev, [param.name]: e.target.value }))
                            }
                            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                          />
                        )}
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <h4 className="flex items-center gap-2 text-sm font-semibold text-white">
                  <History className="h-4 w-4 text-sky-400" />
                  Recent Build History
                </h4>
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        <th className="pb-2 pr-3 font-medium">Build</th>
                        <th className="pb-2 pr-3 font-medium">Status</th>
                        <th className="pb-2 pr-3 font-medium">Duration</th>
                        <th className="pb-2 font-medium">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {(selectedJob.recent_builds || []).map((b) => (
                        <tr key={b.number}>
                          <td className="py-2 pr-3 font-mono text-slate-200">#{b.number}</td>
                          <td className="py-2 pr-3">
                            <StatusBadge
                              status={b.result === 'SUCCESS' ? 'success' : b.result === 'FAILURE' ? 'failed' : 'warning'}
                              label={b.result}
                            />
                          </td>
                          <td className="py-2 pr-3 text-slate-400">
                            {b.duration_ms ? `${(b.duration_ms / 1000).toFixed(1)}s` : '—'}
                          </td>
                          <td className="py-2">
                            <button
                              type="button"
                              onClick={() => handleInspectBuild(b.number)}
                              className="text-sky-400 hover:text-sky-300"
                            >
                              View Logs
                            </button>
                          </td>
                        </tr>
                      ))}
                      {(selectedJob.recent_builds || []).length === 0 ? (
                        <tr>
                          <td colSpan={4} className="py-6 text-center text-slate-500">
                            No builds recorded for this job.
                          </td>
                        </tr>
                      ) : null}
                    </tbody>
                  </table>
                </div>
              </div>

              {selectedBuild ? (
                <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                  <div className="flex items-center justify-between">
                    <h4 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Terminal className="h-4 w-4 text-sky-400" />
                      Build #{selectedBuild.number} Console Output
                    </h4>
                    <span className="text-[11px] text-slate-500">
                      {formatTimestamp(selectedBuild.timestamp)}
                    </span>
                  </div>
                  {selectedBuild.stages_supported && selectedBuild.stages?.length > 0 ? (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {selectedBuild.stages.map((st) => (
                        <span key={st.id} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-300">
                          {st.name}: <strong>{st.status}</strong>
                        </span>
                      ))}
                    </div>
                  ) : selectedBuild.stages_note ? (
                    <p className="mt-2 text-[11px] text-slate-500">{selectedBuild.stages_note}</p>
                  ) : null}
                  <pre className="mt-3 max-h-72 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] leading-relaxed text-slate-300">
                    {consoleText}
                  </pre>
                </div>
              ) : null}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
