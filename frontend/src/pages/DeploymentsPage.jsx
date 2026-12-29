import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  History,
  Rocket,
  RotateCcw,
  Wrench,
} from 'lucide-react';
import ConfirmDialog from '../components/ConfirmDialog';
import StatusBadge from '../components/StatusBadge';
import {
  analyzeIssue,
  executeDeployment,
  listDeployments,
  listTroubleshootCategories,
  rollbackDeployment,
} from '../services/platformService';
import { extractErrorMessage, formatTimestamp } from '../utils/format';

export default function DeploymentsPage() {
  const [tab, setTab] = useState('deploy');
  const [deployments, setDeployments] = useState([]);
  const [storageNotice, setStorageNotice] = useState('');
  const [form, setForm] = useState({
    repository: '',
    branch: 'main',
    jenkins_job: '',
    ecr_repository: '',
    image_tag: '',
    target_ec2_instance_id: '',
    health_check_url: '',
  });
  const [selected, setSelected] = useState(null);
  const [confirmState, setConfirmState] = useState(null);

  // Troubleshooting assistant
  const [categories, setCategories] = useState([]);
  const [errorInput, setErrorInput] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [analysis, setAnalysis] = useState(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadData = useCallback(async () => {
    try {
      const [depRes, catRes] = await Promise.all([
        listDeployments(),
        listTroubleshootCategories(),
      ]);
      setDeployments(depRes.deployments || []);
      setStorageNotice(depRes.storage?.notice || '');
      setCategories(catRes.categories || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load deployments data.'));
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function runDeploy() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const res = await executeDeployment({
        ...form,
        health_check_url: form.health_check_url.trim() || null,
        confirm: true,
      });
      setSelected(res);
      setMessage(`Deployment ${res.id.slice(0, 8)} finished with status '${res.status}'.`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Deployment orchestration failed.'));
    } finally {
      setBusy(false);
      setConfirmState(null);
    }
  }

  async function runRollback(depId) {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const res = await rollbackDeployment(depId, true);
      setSelected(res);
      setMessage(`Rollback ${res.id.slice(0, 8)} completed with status '${res.status}'.`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Rollback failed.'));
    } finally {
      setBusy(false);
      setConfirmState(null);
    }
  }

  async function handleAnalyze(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const res = await analyzeIssue(errorInput, selectedCategory || null);
      setAnalysis(res);
    } catch (err) {
      setError(extractErrorMessage(err, 'Troubleshooting analysis failed.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white">Deployments &amp; Troubleshooting</h2>
        <p className="mt-1 text-xs text-slate-400">
          Validated workflow: GitHub → Jenkins → Docker Build → Amazon ECR → AWS EC2 → Health Check.
          Every prerequisite is checked honestly without assuming downstream steps succeeded.
        </p>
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

      <div className="flex gap-2 border-b border-slate-800 pb-2">
        <button type="button" onClick={() => setTab('deploy')} className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium ${tab === 'deploy' ? 'bg-sky-600/20 text-sky-300 ring-1 ring-sky-500/30' : 'text-slate-400 hover:bg-slate-900'}`}>
          <Rocket className="h-3.5 w-3.5" /> Orchestrate &amp; History ({deployments.length})
        </button>
        <button type="button" onClick={() => setTab('troubleshoot')} className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium ${tab === 'troubleshoot' ? 'bg-sky-600/20 text-sky-300 ring-1 ring-sky-500/30' : 'text-slate-400 hover:bg-slate-900'}`}>
          <Wrench className="h-3.5 w-3.5" /> Troubleshooting Assistant
        </button>
      </div>

      {tab === 'deploy' ? (
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white">Trigger Validated Deployment</h3>
            <div className="grid gap-3 md:grid-cols-3">
              <input value={form.repository} onChange={(e) => setForm((p) => ({ ...p, repository: e.target.value }))} placeholder="GitHub repo (owner/repo)" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
              <input value={form.branch} onChange={(e) => setForm((p) => ({ ...p, branch: e.target.value }))} placeholder="Branch (e.g., main)" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
              <input value={form.jenkins_job} onChange={(e) => setForm((p) => ({ ...p, jenkins_job: e.target.value }))} placeholder="Jenkins Job Name" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
              <input value={form.ecr_repository} onChange={(e) => setForm((p) => ({ ...p, ecr_repository: e.target.value }))} placeholder="ECR Repository Name" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
              <input value={form.image_tag} onChange={(e) => setForm((p) => ({ ...p, image_tag: e.target.value }))} placeholder="Expected Image Tag (v1.0.0)" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
              <input value={form.target_ec2_instance_id} onChange={(e) => setForm((p) => ({ ...p, target_ec2_instance_id: e.target.value }))} placeholder="Target EC2 Instance ID" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white" />
              <input value={form.health_check_url} onChange={(e) => setForm((p) => ({ ...p, health_check_url: e.target.value }))} placeholder="Optional Health Check URL (https://...)" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white md:col-span-2" />
              <button
                type="button"
                disabled={busy || !form.repository || !form.jenkins_job || !form.ecr_repository || !form.image_tag || !form.target_ec2_instance_id}
                onClick={() =>
                  setConfirmState({
                    title: 'Execute Deployment Orchestration?',
                    description: `Validates prerequisites, triggers Jenkins '${form.jenkins_job}', checks ECR '${form.ecr_repository}:${form.image_tag}', and checks EC2 '${form.target_ec2_instance_id}'.`,
                    label: 'Confirm Deployment',
                    danger: false,
                    onConfirm: runDeploy,
                  })
                }
                className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
              >
                Start Deployment
              </button>
            </div>
          </section>

          {selected ? (
            <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-white">
                  Stage Timeline — <span className="font-mono">{selected.id.slice(0, 8)}</span>
                </h4>
                <StatusBadge status={selected.status} />
              </div>
              <ol className="mt-4 space-y-2 text-xs">
                {(selected.stages || []).map((st, idx) => (
                  <li key={idx} className="flex items-start justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2">
                    <div>
                      <p className="font-mono font-medium text-slate-200">{st.name}</p>
                      <p className="text-slate-400">{st.detail}</p>
                    </div>
                    <StatusBadge status={st.status} />
                  </li>
                ))}
              </ol>
            </section>
          ) : null}

          <section className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
              <History className="h-4 w-4 text-sky-400" /> Deployment History
            </h3>
            <table className="mt-3 w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="pb-2 pr-3 font-medium">ID / Image</th>
                  <th className="pb-2 pr-3 font-medium">Repo / Branch</th>
                  <th className="pb-2 pr-3 font-medium">EC2 Target</th>
                  <th className="pb-2 pr-3 font-medium">Status</th>
                  <th className="pb-2 pr-3 font-medium">Started</th>
                  <th className="pb-2 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {deployments.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2.5 pr-3">
                      <button type="button" onClick={() => setSelected(d)} className="text-left hover:text-sky-300">
                        <p className="font-mono text-slate-200">{d.id.slice(0, 8)}</p>
                        <p className="font-mono text-[10px] text-slate-500">{d.docker_image || '—'}</p>
                      </button>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{d.repository} · {d.branch}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-400">{d.target_ec2_instance_id}</td>
                    <td className="py-2.5 pr-3"><StatusBadge status={d.status} /></td>
                    <td className="py-2.5 pr-3 text-slate-500">{formatTimestamp(d.started_at)}</td>
                    <td className="py-2.5">
                      {d.ecr_repository && d.image_tag ? (
                        <button
                          type="button"
                          onClick={() =>
                            setConfirmState({
                              title: `Rollback to ${d.docker_image}?`,
                              description: `Validates image tag '${d.image_tag}' in ECR and checks health URL if configured.`,
                              label: 'Confirm Rollback',
                              danger: true,
                              onConfirm: () => runRollback(d.id),
                            })
                          }
                          className="inline-flex items-center gap-1 text-amber-400 hover:text-amber-300"
                        >
                          <RotateCcw className="h-3 w-3" /> Rollback
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))}
                {deployments.length === 0 ? (
                  <tr><td colSpan={6} className="py-8 text-center text-slate-500">No deployment records exist yet.</td></tr>
                ) : null}
              </tbody>
            </table>
          </section>
        </div>
      ) : (
        <section className="space-y-4">
          <form onSubmit={handleAnalyze} className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white">Diagnose DevOps Failure</h3>
            <select value={selectedCategory} onChange={(e) => setSelectedCategory(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white md:w-80">
              <option value="">Auto-detect category from error message</option>
              {categories.map((c) => (
                <option key={c.category} value={c.category}>{c.category} — {c.summary}</option>
              ))}
            </select>
            <textarea
              rows={4}
              value={errorInput}
              onChange={(e) => setErrorInput(e.target.value)}
              placeholder="Paste Jenkins, Docker, AWS, EC2, Deployment, or Prometheus error text..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-white"
            />
            <button type="submit" disabled={busy} className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500">
              Analyze Issue
            </button>
          </form>

          {analysis ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4 text-xs">
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-semibold text-white">{analysis.error_summary}</h4>
                <span className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[10px] text-slate-400">
                  Auto-fix: {analysis.auto_remediation}
                </span>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <p className="font-semibold text-slate-300">Possible Causes</p>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-400">
                    {analysis.possible_causes.map((item, i) => <li key={i}>{item}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-semibold text-slate-300">Diagnostic Checks</p>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-400">
                    {analysis.diagnostic_checks.map((item, i) => <li key={i}>{item}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-semibold text-slate-300">Suggested Safe Commands</p>
                  <ul className="mt-1.5 space-y-1 font-mono text-sky-300">
                    {analysis.safe_commands.map((cmd, i) => <li key={i}>{cmd}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-semibold text-slate-300">Resolution Steps</p>
                  <ul className="mt-1.5 space-y-1 text-slate-400">
                    {analysis.resolution_steps.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
              </div>
            </div>
          ) : null}
        </section>
      )}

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
