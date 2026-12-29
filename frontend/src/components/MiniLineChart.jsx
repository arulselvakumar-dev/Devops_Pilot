/**
 * Lightweight SVG line chart rendered strictly from real Prometheus query_range data.
 * Shows an honest empty state when no real data points are provided.
 */
export default function MiniLineChart({ points = [], unit = '%', color = '#38bdf8', emptyLabel = 'No metric data available' }) {
  if (!Array.isArray(points) || points.length < 2) {
    return (
      <div className="flex h-36 flex-col items-center justify-center rounded-lg border border-dashed border-slate-800 bg-slate-950/60 px-4 text-center">
        <p className="text-xs font-medium text-slate-400">{emptyLabel}</p>
      </div>
    );
  }

  const width = 360;
  const height = 120;
  const pad = 12;
  const values = points.map((p) => Number(p.value)).filter((v) => Number.isFinite(v));
  const minVal = Math.min(...values, 0);
  const maxVal = Math.max(...values, minVal + 1);
  const span = maxVal - minVal || 1;

  const coords = points.map((pt, idx) => {
    const x = pad + (idx / (points.length - 1)) * (width - pad * 2);
    const y = height - pad - ((Number(pt.value) - minVal) / span) * (height - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  const latest = values[values.length - 1];

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
      <div className="mb-1 flex items-baseline justify-between text-xs">
        <span className="text-slate-500">
          Range: {minVal.toFixed(1)}{unit} – {maxVal.toFixed(1)}{unit}
        </span>
        <span className="font-mono font-semibold text-white">
          Latest: {latest.toFixed(2)}{unit}
        </span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} className="h-28 w-full" role="img" aria-label="Metric time series">
        <polyline
          fill="none"
          stroke={color}
          strokeWidth="2"
          strokeLinejoin="round"
          strokeLinecap="round"
          points={coords.join(' ')}
        />
      </svg>
    </div>
  );
}
