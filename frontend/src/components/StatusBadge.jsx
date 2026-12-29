const VARIANT_CLASSES = {
  healthy: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  connected: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  success: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  succeeded: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  passed: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  running: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  rolled_back: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
  rollback_ready: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
  awaiting_rollout_verification: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  disconnected: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
  not_connected: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  not_configured: 'border-slate-600/50 bg-slate-800/80 text-slate-300',
  postponed: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  data_unavailable: 'border-slate-600/50 bg-slate-800/80 text-slate-300',
  unavailable: 'border-slate-600/50 bg-slate-800/80 text-slate-300',
  skipped: 'border-slate-600/50 bg-slate-800/80 text-slate-400',
  warning: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  unhealthy: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
  error: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
  failed: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
  stopped: 'border-slate-600/50 bg-slate-800/80 text-slate-300',
  exited: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
};

const DOT_CLASSES = {
  healthy: 'bg-emerald-400',
  connected: 'bg-emerald-400',
  success: 'bg-emerald-400',
  succeeded: 'bg-emerald-400',
  passed: 'bg-emerald-400',
  running: 'bg-emerald-400',
  rolled_back: 'bg-sky-400',
  rollback_ready: 'bg-sky-400',
  awaiting_rollout_verification: 'bg-amber-400',
  disconnected: 'bg-rose-400',
  not_connected: 'bg-amber-400',
  not_configured: 'bg-slate-400',
  postponed: 'bg-amber-400',
  data_unavailable: 'bg-slate-400',
  unavailable: 'bg-slate-400',
  skipped: 'bg-slate-500',
  warning: 'bg-amber-400',
  unhealthy: 'bg-rose-400',
  error: 'bg-rose-400',
  failed: 'bg-rose-400',
  stopped: 'bg-slate-400',
  exited: 'bg-rose-400',
};

export default function StatusBadge({ status = 'data_unavailable', label }) {
  const normalized = String(status).toLowerCase();
  const classes = VARIANT_CLASSES[normalized] || VARIANT_CLASSES.data_unavailable;
  const dot = DOT_CLASSES[normalized] || DOT_CLASSES.data_unavailable;
  const text = label || status.replace(/_/g, ' ');

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {text}
    </span>
  );
}
