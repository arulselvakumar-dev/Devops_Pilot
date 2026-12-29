import { Link } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function MetricCard({
  title,
  icon: Icon,
  metric,
  actionLabel = 'Configure Integration',
  actionTo = '/integrations',
}) {
  const hasRealValue = metric?.value !== null && metric?.value !== undefined;
  const badgeStatus = metric?.status || 'data_unavailable';
  const badgeLabel = metric?.label || 'Data Unavailable';

  return (
    <article className="flex flex-col justify-between rounded-xl border border-slate-800/90 bg-slate-900/70 p-5 transition-colors hover:border-slate-700">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            {Icon ? (
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-800 bg-slate-950/70 text-sky-400">
                <Icon className="h-4 w-4" />
              </div>
            ) : null}
            <h3 className="text-sm font-medium text-slate-300">{title}</h3>
          </div>
          {metric?.planned_phase ? (
            <span className="rounded border border-slate-700/80 bg-slate-800/70 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
              {metric.planned_phase}
            </span>
          ) : null}
        </div>

        <div className="mt-4">
          {hasRealValue ? (
            <p className="text-2xl font-semibold tracking-tight text-white">
              {metric.value}
            </p>
          ) : (
            <div className="flex items-center gap-2">
              <StatusBadge status={badgeStatus} label={badgeLabel} />
            </div>
          )}
          <p className="mt-2.5 text-xs leading-relaxed text-slate-400">
            {metric?.reason || 'Integration has not yet been implemented.'}
          </p>
        </div>
      </div>

      <div className="mt-4 border-t border-slate-800/70 pt-3">
        <Link
          to={actionTo}
          className="inline-flex items-center gap-1 text-xs font-medium text-sky-400 transition-colors hover:text-sky-300"
        >
          {actionLabel}
          <ArrowUpRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </article>
  );
}
