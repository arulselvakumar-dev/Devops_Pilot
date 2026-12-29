import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Box,
  CheckCircle2,
  Layers,
  Network,
  Play,
  RefreshCw,
  RotateCw,
  Square,
  Terminal,
  Trash2,
} from 'lucide-react';
import ConfirmDialog from '../components/ConfirmDialog';
import StatusBadge from '../components/StatusBadge';
import {
  buildDockerImage,
  dockerContainerAction,
  executeCommand,
  getCommandHistory,
  getDockerConfig,
  getDockerContainerLogs,
  getDockerContainerStats,
  listAllowedCommands,
  listDockerContainers,
  listDockerImages,
  listDockerNetworks,
  listDockerVolumes,
  pullDockerImage,
  removeDockerImage,
  saveDockerConfig,
  testDocker,
} from '../services/platformService';
import { extractErrorMessage, formatTimestamp } from '../utils/format';

export default function DockerPage() {
  const [tab, setTab] = useState('containers');
  const [config, setConfig] = useState(null);
  const [hostInput, setHostInput] = useState('');
  const [info, setInfo] = useState(null);
  const [containers, setContainers] = useState([]);
  const [images, setImages] = useState([]);
  const [networks, setNetworks] = useState([]);
  const [volumes, setVolumes] = useState([]);
  const [logsView, setLogsView] = useState(null);
  const [statsView, setStatsView] = useState(null);
  const [pullForm, setPullForm] = useState({ repository: '', tag: 'latest' });
  const [buildForm, setBuildForm] = useState({ build_path: '', tag: '' });

  // Safe command execution
  const [allowedCmds, setAllowedCmds] = useState([]);
  const [cmdHistory, setCmdHistory] = useState([]);
  const [selectedCmd, setSelectedCmd] = useState('docker_ps');
  const [cmdTarget, setCmdTarget] = useState('');
  const [cmdBuildPath, setCmdBuildPath] = useState('');
  const [lastCmdOutput, setLastCmdOutput] = useState(null);

  const [confirmState, setConfirmState] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadMeta = useCallback(async () => {
    try {
      const [cfgRes, cmdRes, histRes] = await Promise.all([
        getDockerConfig(),
        listAllowedCommands(),
        getCommandHistory(),
      ]);
      setConfig(cfgRes.config);
      setHostInput(cfgRes.config?.url || '');
      setAllowedCmds(cmdRes.commands || []);
      setCmdHistory(histRes.history || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load Docker configuration.'));
    }
  }, []);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  async function refreshAll() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const ping = await testDocker();
      setInfo(ping);
      setConfig((prev) => (prev ? { ...prev, status: 'connected' } : prev));
      const [cRes, iRes, nRes, vRes] = await Promise.all([
        listDockerContainers(),
        listDockerImages(),
        listDockerNetworks(),
        listDockerVolumes(),
      ]);
      setContainers(cRes.containers || []);
      setImages(iRes.images || []);
      setNetworks(nRes.networks || []);
      setVolumes(vRes.volumes || []);
      setMessage(`Connected to Docker Engine ${ping.version || ''}.`);
    } catch (err) {
      setInfo(null);
      setConfig((prev) => (prev ? { ...prev, status: 'disconnected' } : prev));
      setError(extractErrorMessage(err, 'Unable to connect to Docker Engine.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveConfig(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const res = await saveDockerConfig({ host: hostInput.trim() });
      setConfig(res.config);
      setMessage('Docker host configuration saved in backend memory.');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to save Docker host.'));
    } finally {
      setBusy(false);
    }
  }

  async function runContainerAction(id, action, confirm = false) {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      await dockerContainerAction(id, action, confirm);
      setMessage(`Action '${action}' completed on container ${id}.`);
      const cRes = await listDockerContainers();
      setContainers(cRes.containers || []);
    } catch (err) {
      setError(extractErrorMessage(err, `Failed to ${action} container.`));
    } finally {
      setBusy(false);
      setConfirmState(null);
    }
  }

  async function handleViewLogs(id) {
    setError('');
    try {
      const res = await getDockerContainerLogs(id);
      setLogsView(res);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to fetch container logs.'));
    }
  }

  async function handleViewStats(id) {
    setError('');
    try {
      const res = await getDockerContainerStats(id);
      setStatsView(res);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to fetch container stats.'));
    }
  }

  async function handlePullImage(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');
    try {
      await pullDockerImage(pullForm.repository.trim(), pullForm.tag.trim() || 'latest');
      setMessage(`Pulled ${pullForm.repository}:${pullForm.tag || 'latest'}.`);
      setPullForm({ repository: '', tag: 'latest' });
      const iRes = await listDockerImages();
      setImages(iRes.images || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Image pull failed.'));
    } finally {
      setBusy(false);
    }
  }

  async function runConfirmedBuild() {
    setBusy(true);
    setError('');
    try {
      const res = await buildDockerImage(buildForm.build_path.trim(), buildForm.tag.trim(), true);
      setMessage(`Built image '${res.tag}'.`);
      setLogsView({ name: res.tag, logs: res.logs });
      const iRes = await listDockerImages();
      setImages(iRes.images || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Docker build failed.'));
    } finally {
      setBusy(false);
      setConfirmState(null);
    }
  }

  async function runRemoveImage(imageId) {
    setBusy(true);
    setError('');
    try {
      await removeDockerImage(imageId, true);
      setMessage(`Removed image ${imageId}.`);
      const iRes = await listDockerImages();
      setImages(iRes.images || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to remove image.'));
    } finally {
      setBusy(false);
      setConfirmState(null);
    }
  }

  const activeCmdSpec = allowedCmds.find((c) => c.command_id === selectedCmd);

  async function runSafeCommand(confirm = false) {
    setBusy(true);
    setError('');
    try {
      const rec = await executeCommand({
        command_id: selectedCmd,
        target: cmdTarget.trim() || null,
        build_path: cmdBuildPath.trim() || null,
        confirm,
      });
      setLastCmdOutput(rec);
      const hist = await getCommandHistory();
      setCmdHistory(hist.history || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Command execution rejected.'));
    } finally {
      setBusy(false);
      setConfirmState(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-lg font-semibold text-white">Docker Management</h2>
            <StatusBadge status={config?.status || 'not_configured'} />
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Docker Engine API management and strictly allowlisted CLI Command Execution Manager.
            Docker socket is never exposed to the browser.
          </p>
        </div>
        <button
          type="button"
          onClick={refreshAll}
          disabled={busy}
          className="inline-flex items-center gap-2 self-start rounded-lg bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
          Test & Refresh Docker
        </button>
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

      {/* Host Config & System Info */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <form onSubmit={handleSaveConfig} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label htmlFor="dk-host" className="mb-1 block text-xs text-slate-400">
              Docker Host (leave empty for local daemon; port 2375 blocked)
            </label>
            <input
              id="dk-host"
              type="text"
              value={hostInput}
              onChange={(e) => setHostInput(e.target.value)}
              placeholder="Default local socket / npipe:////./pipe/docker_engine"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white focus:border-sky-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg border border-sky-500/40 bg-sky-600/20 px-4 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-600/30"
          >
            Save Host
          </button>
        </form>
        {info ? (
          <div className="mt-4 grid gap-3 border-t border-slate-800 pt-4 text-xs sm:grid-cols-4">
            <div><span className="text-slate-500">Version:</span> <span className="font-mono text-slate-200">{info.version}</span></div>
            <div><span className="text-slate-500">Running:</span> <span className="text-slate-200">{info.containers_running}/{info.containers_total}</span></div>
            <div><span className="text-slate-500">Images:</span> <span className="text-slate-200">{info.images}</span></div>
            <div><span className="text-slate-500">OS:</span> <span className="text-slate-200">{info.os}</span></div>
          </div>
        ) : null}
      </section>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-2">
        {[
          { id: 'containers', label: `Containers (${containers.length})`, icon: Box },
          { id: 'images', label: `Images (${images.length})`, icon: Layers },
          { id: 'netvol', label: `Networks & Volumes`, icon: Network },
          { id: 'commands', label: 'Command Execution Manager', icon: Terminal },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium ${
              tab === id
                ? 'bg-sky-600/20 text-sky-300 ring-1 ring-sky-500/30'
                : 'text-slate-400 hover:bg-slate-900 hover:text-white'
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>

      {tab === 'containers' ? (
        <section className="space-y-4">
          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="pb-2 pr-3 font-medium">Name</th>
                  <th className="pb-2 pr-3 font-medium">Image</th>
                  <th className="pb-2 pr-3 font-medium">Status</th>
                  <th className="pb-2 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {containers.map((c) => (
                  <tr key={c.id}>
                    <td className="py-2.5 pr-3 font-medium text-slate-200">
                      {c.name} <span className="font-mono text-[10px] text-slate-500">({c.id})</span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-400">{c.image}</td>
                    <td className="py-2.5 pr-3"><StatusBadge status={c.status} /></td>
                    <td className="py-2.5">
                      <div className="flex flex-wrap gap-1.5">
                        <button type="button" onClick={() => runContainerAction(c.id, 'start')} title="Start" className="rounded border border-slate-700 p-1 text-emerald-400 hover:bg-slate-800"><Play className="h-3.5 w-3.5" /></button>
                        <button type="button" onClick={() => runContainerAction(c.id, 'stop')} title="Stop" className="rounded border border-slate-700 p-1 text-amber-400 hover:bg-slate-800"><Square className="h-3.5 w-3.5" /></button>
                        <button type="button" onClick={() => runContainerAction(c.id, 'restart')} title="Restart" className="rounded border border-slate-700 p-1 text-sky-400 hover:bg-slate-800"><RotateCw className="h-3.5 w-3.5" /></button>
                        <button type="button" onClick={() => handleViewLogs(c.id)} className="rounded border border-slate-700 px-2 py-0.5 text-[11px] text-slate-300 hover:bg-slate-800">Logs</button>
                        <button type="button" onClick={() => handleViewStats(c.id)} className="rounded border border-slate-700 px-2 py-0.5 text-[11px] text-slate-300 hover:bg-slate-800">Stats</button>
                        <button
                          type="button"
                          onClick={() =>
                            setConfirmState({
                              title: `Remove container '${c.name}'?`,
                              description: 'This will remove the container permanently (non-forced). Confirm to continue.',
                              label: 'Remove Container',
                              onConfirm: () => runContainerAction(c.id, 'remove', true),
                            })
                          }
                          title="Remove"
                          className="rounded border border-slate-700 p-1 text-rose-400 hover:bg-rose-500/10"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {containers.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="py-8 text-center text-slate-500">
                      No containers loaded. Click <strong>Test &amp; Refresh Docker</strong> to query the Docker Engine API.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>

          {statsView ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 text-xs">
              <p className="font-semibold text-white">Stats Snapshot — {statsView.name}</p>
              <p className="mt-1 font-mono text-slate-300">
                CPU: {statsView.cpu_percent}% · Memory: {statsView.memory_percent}% ({(statsView.memory_usage_bytes / 1048576).toFixed(1)} MB)
              </p>
            </div>
          ) : null}

          {logsView ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs font-semibold text-white">Logs — {logsView.name}</p>
              <pre className="mt-2 max-h-64 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
                {logsView.logs || '(No logs returned.)'}
              </pre>
            </div>
          ) : null}
        </section>
      ) : null}

      {tab === 'images' ? (
        <section className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <form onSubmit={handlePullImage} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
              <h3 className="text-sm font-semibold text-white">Pull Image</h3>
              <div className="flex gap-2">
                <input required value={pullForm.repository} onChange={(e) => setPullForm((p) => ({ ...p, repository: e.target.value }))} placeholder="nginx" className="flex-1 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-white" />
                <input value={pullForm.tag} onChange={(e) => setPullForm((p) => ({ ...p, tag: e.target.value }))} placeholder="latest" className="w-28 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-white" />
                <button type="submit" disabled={busy} className="rounded bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500">Pull</button>
              </div>
            </form>
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
              <h3 className="text-sm font-semibold text-white">Build Image (Authorized Directory)</h3>
              <div className="flex gap-2">
                <input value={buildForm.build_path} onChange={(e) => setBuildForm((p) => ({ ...p, build_path: e.target.value }))} placeholder="Directory inside DOCKER_ALLOWED_BUILD_ROOTS" className="flex-1 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-white" />
                <input value={buildForm.tag} onChange={(e) => setBuildForm((p) => ({ ...p, tag: e.target.value }))} placeholder="app:v1" className="w-28 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-white" />
                <button
                  type="button"
                  disabled={busy || !buildForm.build_path || !buildForm.tag}
                  onClick={() =>
                    setConfirmState({
                      title: `Build image '${buildForm.tag}'?`,
                      description: `Runs docker build from authorized path '${buildForm.build_path}'.`,
                      label: 'Start Build',
                      danger: false,
                      onConfirm: runConfirmedBuild,
                    })
                  }
                  className="rounded bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-500 disabled:opacity-50"
                >
                  Build
                </button>
              </div>
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="pb-2 pr-3 font-medium">Tags</th>
                  <th className="pb-2 pr-3 font-medium">ID</th>
                  <th className="pb-2 pr-3 font-medium">Size</th>
                  <th className="pb-2 font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {images.map((img) => (
                  <tr key={img.full_id}>
                    <td className="py-2 pr-3 font-mono text-slate-200">{(img.tags || []).join(', ')}</td>
                    <td className="py-2 pr-3 font-mono text-slate-400">{img.id}</td>
                    <td className="py-2 pr-3 text-slate-400">{(img.size_bytes / 1048576).toFixed(1)} MB</td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() =>
                          setConfirmState({
                            title: `Remove image '${img.tags?.[0] || img.id}'?`,
                            description: 'This removes the image from the Docker host if no container references it.',
                            label: 'Remove Image',
                            onConfirm: () => runRemoveImage(img.full_id),
                          })
                        }
                        className="text-rose-400 hover:text-rose-300"
                      >
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
                {images.length === 0 ? (
                  <tr><td colSpan={4} className="py-8 text-center text-slate-500">No Docker images loaded.</td></tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {tab === 'netvol' ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">Networks ({networks.length})</h3>
            <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
              {networks.map((n) => (
                <li key={n.id} className="flex justify-between py-2"><span className="font-medium text-slate-200">{n.name}</span><span className="font-mono text-slate-500">{n.driver} · {n.scope}</span></li>
              ))}
              {networks.length === 0 ? <li className="py-6 text-center text-slate-500">No networks loaded.</li> : null}
            </ul>
          </section>
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">Volumes ({volumes.length})</h3>
            <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
              {volumes.map((v) => (
                <li key={v.name} className="py-2"><p className="font-mono text-slate-200">{v.name}</p><p className="text-[11px] text-slate-500">{v.driver}</p></li>
              ))}
              {volumes.length === 0 ? <li className="py-6 text-center text-slate-500">No volumes loaded.</li> : null}
            </ul>
          </section>
        </div>
      ) : null}

      {tab === 'commands' ? (
        <section className="space-y-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-white">Controlled Command Execution Manager</h3>
              <p className="mt-1 text-xs text-slate-400">
                Strict allowlist with <code className="font-mono">shell=False</code> and argument validation. Arbitrary shell commands are forbidden.
              </p>
            </div>
            <div className="grid gap-3 md:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-slate-400">Allowlisted Command</label>
                <select value={selectedCmd} onChange={(e) => setSelectedCmd(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white">
                  {allowedCmds.map((c) => (
                    <option key={c.command_id} value={c.command_id}>{c.display}</option>
                  ))}
                </select>
              </div>
              {activeCmdSpec?.requires_target ? (
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Target / Image Tag</label>
                  <input value={cmdTarget} onChange={(e) => setCmdTarget(e.target.value)} placeholder="container-id or image:tag" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
                </div>
              ) : null}
              {activeCmdSpec?.requires_build_path ? (
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Authorized Directory</label>
                  <input value={cmdBuildPath} onChange={(e) => setCmdBuildPath(e.target.value)} placeholder="/path/inside/allowed-root" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
                </div>
              ) : null}
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                if (activeCmdSpec?.destructive) {
                  setConfirmState({
                    title: `Execute '${activeCmdSpec.display}'?`,
                    description: 'This command modifies Docker state. Confirm to run with strict argument validation.',
                    label: 'Run Command',
                    danger: false,
                    onConfirm: () => runSafeCommand(true),
                  });
                } else {
                  runSafeCommand(false);
                }
              }}
              className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
            >
              Execute Allowlisted Command
            </button>

            {lastCmdOutput ? (
              <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span className="font-mono">{lastCmdOutput.display} · exit {lastCmdOutput.exit_code} · {lastCmdOutput.duration_ms}ms</span>
                  <StatusBadge status={lastCmdOutput.status} />
                </div>
                <pre className="mt-2 max-h-56 overflow-auto font-mono text-[11px] text-slate-200">
                  {lastCmdOutput.stdout || lastCmdOutput.stderr || '(no output)'}
                </pre>
              </div>
            ) : null}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h4 className="text-sm font-semibold text-white">Recent Command History (In-Memory)</h4>
            <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
              {cmdHistory.map((h) => (
                <li key={h.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span className="font-mono text-slate-300">{h.display} {h.target || ''}</span>
                  <span className="flex items-center gap-2 text-[11px] text-slate-500">
                    <StatusBadge status={h.status} />
                    {formatTimestamp(h.started_at)}
                  </span>
                </li>
              ))}
              {cmdHistory.length === 0 ? <li className="py-6 text-center text-slate-500">No commands executed yet.</li> : null}
            </ul>
          </div>
        </section>
      ) : null}

      <ConfirmDialog
        open={Boolean(confirmState)}
        title={confirmState?.title || ''}
        description={confirmState?.description || ''}
        confirmLabel={confirmState?.label || 'Confirm'}
        danger={confirmState?.danger !== false}
        loading={busy}
        onConfirm={() => confirmState?.onConfirm?.()}
        onCancel={() => setConfirmState(null)}
      />
    </div>
  );
}
