import { Link } from 'react-router-dom';
import { ArrowRight, Plug, ShieldAlert } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function ModuleHeader({
  title,
  icon: Icon,
  phase,
  status = 'not_connected',
  statusLabel = 'Not Connected',
  description,
  notice,
  actionTo = '/integrations',
  actionLabel = 'Configure Integration',
}) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 sm:p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3.5">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-slate-700/80 bg-slate-950 text-sky-400">
            {Icon ? <Icon className="h-5 w-5" /> : <Plug className="h-5 w-5" />}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-white">{title}</h2>
              <StatusBadge status={status} label={statusLabel} />
              <span className="rounded border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-[11px] font-medium text-slate-300">
                Target: {phase}
              </span>
            </div>
            <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-slate-400">
              {description}
            </p>
          </div>
        </div>

        <Link
          to={actionTo}
          className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg border border-sky-500/30 bg-sky-600/15 px-3.5 py-2 text-xs font-medium text-sky-300 transition-colors hover:bg-sky-600/25"
        >
          {actionLabel}
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {notice ? (
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3.5 py-2.5 text-xs leading-relaxed text-amber-200/90">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <p>{notice}</p>
        </div>
      ) : null}
    </section>
  );
}
