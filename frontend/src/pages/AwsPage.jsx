import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Cloud,
  Layers,
  RefreshCw,
  Server,
} from 'lucide-react';
import ConfirmDialog from '../components/ConfirmDialog';
import StatusBadge from '../components/StatusBadge';
import {
  ec2InstanceAction,
  getAwsConfig,
  listEc2Instances,
  listEcrImages,
  listEcrRepositories,
  saveAwsConfig,
  testAws,
} from '../services/platformService';
import { extractErrorMessage, formatTimestamp } from '../utils/format';

const AWS_REGIONS = [
  'ap-south-1',
  'ap-south-2',
  'us-east-1',
  'us-east-2',
  'us-west-2',
  'eu-west-1',
  'ap-southeast-1',
];

export default function AwsPage() {
  const [tab, setTab] = useState('ec2');
  const [config, setConfig] = useState(null);
  const [form, setForm] = useState({ region: 'ap-south-1', profile: '' });
  const [identity, setIdentity] = useState(null);
  const [instances, setInstances] = useState([]);
  const [repos, setRepos] = useState([]);
  const [selectedRepo, setSelectedRepo] = useState('');
  const [images, setImages] = useState([]);
  const [confirmState, setConfirmState] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadConfig = useCallback(async () => {
    try {
      const res = await getAwsConfig();
      setConfig(res.config);
      setForm({
        region: res.config?.region || 'ap-south-1',
        profile: res.config?.profile || '',
      });
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load AWS config.'));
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
      const res = await saveAwsConfig({
        region: form.region.trim(),
        profile: form.profile.trim(),
      });
      setConfig(res.config);
      setMessage(`Saved AWS settings (region: ${form.region}).`);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to save AWS configuration.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleTestAndLoad() {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const idInfo = await testAws();
      setIdentity(idInfo);
      setConfig((prev) => (prev ? { ...prev, status: 'connected' } : prev));
      const [ec2Res, ecrRes] = await Promise.all([
        listEc2Instances(),
        listEcrRepositories(),
      ]);
      setInstances(ec2Res.instances || []);
      setRepos(ecrRes.repositories || []);
      setMessage(`Connected to AWS (${idInfo.region}, ${ec2Res.count} EC2, ${ecrRes.count} ECR repos).`);
    } catch (err) {
      setIdentity(null);
      setConfig((prev) => (prev ? { ...prev, status: 'disconnected' } : prev));
      setError(extractErrorMessage(err, 'AWS connection check failed.'));
    } finally {
      setBusy(false);
    }
  }

  async function handleLoadImages(repoName) {
    setSelectedRepo(repoName);
    setBusy(true);
    setError('');
    try {
      const res = await listEcrImages(repoName);
      setImages(res.images || []);
    } catch (err) {
      setError(extractErrorMessage(err, `Failed to list images for ${repoName}.`));
    } finally {
      setBusy(false);
    }
  }

  async function runInstanceAction(instanceId, action) {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      await ec2InstanceAction(instanceId, action, true);
      setMessage(`Requested '${action}' on ${instanceId}.`);
      const ec2Res = await listEc2Instances();
      setInstances(ec2Res.instances || []);
    } catch (err) {
      setError(extractErrorMessage(err, `EC2 ${action} failed.`));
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
            <h2 className="text-lg font-semibold text-white">AWS Infrastructure</h2>
            <StatusBadge status={config?.status || 'not_configured'} />
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Boto3 EC2 &amp; Amazon ECR management using IAM roles, environment credentials, or local shared profiles.
            Automatic EC2 termination is prohibited.
          </p>
        </div>
        <button
          type="button"
          onClick={handleTestAndLoad}
          disabled={busy}
          className="inline-flex items-center gap-2 self-start rounded-lg bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
          Test & Refresh AWS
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

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <form onSubmit={handleSaveConfig} className="grid gap-4 md:grid-cols-3">
          <div>
            <label htmlFor="aws-region" className="mb-1 block text-xs text-slate-400">AWS Region</label>
            <select
              id="aws-region"
              value={form.region}
              onChange={(e) => setForm((p) => ({ ...p, region: e.target.value }))}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              {AWS_REGIONS.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="aws-profile" className="mb-1 block text-xs text-slate-400">
              Shared Credentials Profile (optional — leave blank for IAM role/env)
            </label>
            <input
              id="aws-profile"
              type="text"
              value={form.profile}
              onChange={(e) => setForm((p) => ({ ...p, profile: e.target.value }))}
              placeholder="default"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg border border-sky-500/40 bg-sky-600/20 px-4 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-600/30"
            >
              Save AWS Settings
            </button>
          </div>
        </form>
        {identity ? (
          <div className="mt-4 grid gap-3 border-t border-slate-800 pt-4 text-xs sm:grid-cols-3">
            <div><span className="text-slate-500">Account:</span> <span className="font-mono text-slate-200">{identity.account_masked}</span></div>
            <div><span className="text-slate-500">Region:</span> <span className="font-mono text-slate-200">{identity.region}</span></div>
            <div className="truncate"><span className="text-slate-500">Auth:</span> <span className="text-slate-200">{identity.auth_source}</span></div>
          </div>
        ) : null}
      </section>

      <div className="flex gap-2 border-b border-slate-800 pb-2">
        <button
          type="button"
          onClick={() => setTab('ec2')}
          className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium ${tab === 'ec2' ? 'bg-sky-600/20 text-sky-300 ring-1 ring-sky-500/30' : 'text-slate-400 hover:bg-slate-900'}`}
        >
          <Server className="h-3.5 w-3.5" /> EC2 Instances ({instances.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('ecr')}
          className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium ${tab === 'ecr' ? 'bg-sky-600/20 text-sky-300 ring-1 ring-sky-500/30' : 'text-slate-400 hover:bg-slate-900'}`}
        >
          <Layers className="h-3.5 w-3.5" /> Amazon ECR ({repos.length})
        </button>
      </div>

      {tab === 'ec2' ? (
        <section className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="pb-2 pr-3 font-medium">Name / ID</th>
                <th className="pb-2 pr-3 font-medium">Type / AZ</th>
                <th className="pb-2 pr-3 font-medium">IPs</th>
                <th className="pb-2 pr-3 font-medium">State</th>
                <th className="pb-2 pr-3 font-medium">Checks</th>
                <th className="pb-2 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {instances.map((inst) => (
                <tr key={inst.instance_id}>
                  <td className="py-2.5 pr-3">
                    <p className="font-medium text-slate-200">{inst.name}</p>
                    <p className="font-mono text-[10px] text-slate-500">{inst.instance_id}</p>
                  </td>
                  <td className="py-2.5 pr-3 text-slate-400">{inst.instance_type} · {inst.availability_zone}</td>
                  <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-300">
                    {inst.public_ip || '—'} / {inst.private_ip || '—'}
                  </td>
                  <td className="py-2.5 pr-3"><StatusBadge status={inst.state} /></td>
                  <td className="py-2.5 pr-3 text-[11px] text-slate-400">
                    {inst.system_status} / {inst.instance_status}
                  </td>
                  <td className="py-2.5">
                    <div className="flex gap-1.5">
                      {['start', 'stop', 'reboot'].map((action) => (
                        <button
                          key={action}
                          type="button"
                          onClick={() =>
                            setConfirmState({
                              title: `${action.toUpperCase()} EC2 instance '${inst.name}'?`,
                              description: `Requests AWS EC2 ${action} for ${inst.instance_id} in ${form.region}. Confirm to proceed.`,
                              label: `Confirm ${action}`,
                              danger: action === 'stop',
                              onConfirm: () => runInstanceAction(inst.instance_id, action),
                            })
                          }
                          className="rounded border border-slate-700 px-2 py-0.5 text-[11px] capitalize text-slate-300 hover:bg-slate-800"
                        >
                          {action}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
              {instances.length === 0 ? (
                <tr><td colSpan={6} className="py-8 text-center text-slate-500">No EC2 instances loaded. Configure AWS credentials and click <strong>Test &amp; Refresh AWS</strong>.</td></tr>
              ) : null}
            </tbody>
          </table>
        </section>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Cloud className="h-4 w-4 text-sky-400" /> ECR Repositories
            </h3>
            <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
              {repos.map((r) => (
                <li key={r.repository_name} className="py-2.5">
                  <button type="button" onClick={() => handleLoadImages(r.repository_name)} className="text-left hover:text-sky-300">
                    <p className="font-medium text-slate-200">{r.repository_name}</p>
                    <p className="break-all font-mono text-[10px] text-slate-500">{r.repository_uri}</p>
                  </button>
                </li>
              ))}
              {repos.length === 0 ? <li className="py-6 text-center text-slate-500">No ECR repositories loaded.</li> : null}
            </ul>
          </section>
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">
              Images {selectedRepo ? `— ${selectedRepo}` : ''}
            </h3>
            <ul className="mt-3 divide-y divide-slate-800/70 text-xs">
              {images.map((img) => (
                <li key={img.image_digest} className="py-2.5">
                  <p className="font-mono text-sky-300">{(img.image_tags || []).join(', ')}</p>
                  <p className="truncate font-mono text-[10px] text-slate-500">{img.image_digest}</p>
                  <p className="text-[11px] text-slate-500">
                    {(img.size_bytes / 1048576).toFixed(1)} MB · Pushed {formatTimestamp(img.pushed_at)}
                  </p>
                </li>
              ))}
              {images.length === 0 ? <li className="py-6 text-center text-slate-500">Select a repository to view image tags and digests.</li> : null}
            </ul>
          </section>
        </div>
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
