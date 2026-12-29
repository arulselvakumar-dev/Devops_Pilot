// When false, DevOpsPilot opens directly to the dashboard and module views
// in temporary database-free preview mode without fake authentication or data.
// Set VITE_AUTH_REQUIRED=true once PostgreSQL is enabled on the backend.
export const AUTH_REQUIRED = import.meta.env.VITE_AUTH_REQUIRED === 'true';
