import { Loader2 } from 'lucide-react';

export default function LoadingSpinner({ label = 'Loading...', fullScreen = false }) {
  const wrapperClass = fullScreen
    ? 'flex min-h-screen items-center justify-center bg-slate-950 text-slate-300'
    : 'flex items-center justify-center py-12 text-slate-300';

  return (
    <div className={wrapperClass} role="status" aria-live="polite">
      <div className="flex items-center gap-3 rounded-lg border border-slate-800 bg-slate-900/70 px-4 py-3">
        <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
        <span className="text-sm font-medium">{label}</span>
      </div>
    </div>
  );
}
