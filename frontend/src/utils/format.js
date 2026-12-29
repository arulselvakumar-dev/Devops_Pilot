export function formatTimestamp(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function isDatabaseUnavailableError(error) {
  return (
    error?.response?.status === 503 &&
    error?.response?.data?.error_code === 'database_unavailable'
  );
}

export function extractErrorMessage(error, fallback = 'An unexpected error occurred.') {
  const data = error?.response?.data;
  const detail = data?.detail;
  const requestId = data?.request_id || error?.response?.headers?.['x-request-id'];
  const suffix = requestId ? ` (ref: ${requestId.slice(0, 8)})` : '';

  if (typeof detail === 'string' && detail.trim()) {
    return `${detail}${suffix}`;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const joined = detail
      .map((item) => item?.msg || '')
      .filter(Boolean)
      .join(' ');
    if (joined) return `${joined}${suffix}`;
  }
  if (error?.code === 'ERR_NETWORK') {
    return 'Unable to reach the DevOpsPilot backend API. Confirm FastAPI is running on http://localhost:8000.';
  }
  if (error?.code === 'ECONNABORTED') {
    return 'The backend API request timed out. Please retry in a moment.';
  }
  return error?.message || fallback;
}
