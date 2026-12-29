import { Link } from 'react-router-dom';
import { ArrowRight, Plug, ShieldAlert } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function EmptyModuleView({
  title,
  icon: Icon,
  phase,
  statusLabel = 'Not Connected',
  description,
  plannedCapabilities = [],
  integrationType,
}) {
  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 sm:p-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-slate-700/80 bg-slate-950 text-sky-400">
              {Icon ? <Icon className="h-6 w-6" /> : <Plug className="h-6 w-6" />}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-xl font-semibold text-white">{title}</h2>
                <StatusBadge status="not_connected" label={statusLabel} />
                <span className="rounded-md border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs font-medium text-slate-300">
                  Scheduled: {phase}
                </span>
              </div>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
                {description}
              </p>
            </div>
          </div>

          <Link
            to="/integrations"
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-sky-500"
          >
            Configure Integration
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-6 rounded-lg border border-amber-500/20 bg-amber-500/5 p-4 text-xs leading-relaxed text-amber-200/90">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <p>
              <strong>No Simulated Data:</strong> DevOpsPilot does not display fabricated metrics,
              mock logs, or fake connection states. Real {integrationType || title} data will
              appear here after the {phase} backend adapter is implemented and connected.
            </p>
          </div>
        </div>
      </section>

      {plannedCapabilities.length > 0 ? (
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
            Planned Capabilities ({phase})
          </h3>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2">
            {plannedCapabilities.map((item) => (
              <li
                key={item}
                className="flex items-start gap-2.5 rounded-lg border border-slate-800/80 bg-slate-950/60 px-4 py-3 text-sm text-slate-300"
              >
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-400" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
