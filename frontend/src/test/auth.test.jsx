import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../context/AuthContext';
import App from '../App';

vi.mock('../utils/config', () => ({
  AUTH_REQUIRED: true,
}));

vi.mock('../services/authService', () => ({
  fetchCurrentUser: vi.fn(),
  fetchRegistrationStatus: vi.fn(),
  loginUser: vi.fn(),
  logoutUser: vi.fn(),
  registerOwner: vi.fn(),
}));

vi.mock('../services/healthService', () => ({
  fetchBackendHealth: vi.fn().mockResolvedValue({
    status: 'healthy',
    environment: 'test',
    uptime_seconds: 12.5,
  }),
  fetchDatabaseHealth: vi.fn().mockResolvedValue({
    status: 'healthy',
    connected: true,
    error: null,
  }),
}));

vi.mock('../services/dashboardService', () => ({
  fetchDashboardOverview: vi.fn().mockResolvedValue({
    backend_status: 'healthy',
    database_status: 'healthy',
    total_configured_integrations: 0,
    total_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Phase 6', planned_phase: 'Phase 6' },
    successful_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Phase 6', planned_phase: 'Phase 6' },
    failed_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Phase 6', planned_phase: 'Phase 6' },
    running_containers: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Phase 3', planned_phase: 'Phase 3' },
    jenkins_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Phase 2', planned_phase: 'Phase 2' },
    aws_connection_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Phase 4', planned_phase: 'Phase 4' },
    monitoring_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Phase 5', planned_phase: 'Phase 5' },
    integrations: [],
  }),
  fetchDashboardActivities: vi.fn().mockResolvedValue([]),
}));

import * as authService from '../services/authService';

function renderApp(initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe('Authentication and Protected Routes', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('redirects unauthenticated users from protected dashboard to login page', async () => {
    authService.fetchCurrentUser.mockRejectedValue(new Error('Unauthorized'));
    renderApp('/');

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /sign in to devopspilot/i })).toBeInTheDocument();
    });
  });

  it('renders registration page when registration is open', async () => {
    authService.fetchCurrentUser.mockRejectedValue(new Error('Unauthorized'));
    authService.fetchRegistrationStatus.mockResolvedValue({
      registration_open: true,
      policy: 'single_owner',
    });

    renderApp('/register');

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /owner account setup/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /create owner account/i })).toBeInTheDocument();
    });
  });

  it('logs out an authenticated user and redirects to login', async () => {
    const user = userEvent.setup();
    authService.fetchCurrentUser.mockResolvedValue({
      id: 'user-1',
      username: 'devops_owner',
      email: 'owner@devopspilot.local',
      is_active: true,
      created_at: '2026-12-29T00:00:00Z',
    });
    authService.logoutUser.mockResolvedValue({ message: 'Signed out successfully.' });

    renderApp('/');

    await waitFor(() => {
      expect(screen.getByText('Platform Overview')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /logout/i }));

    await waitFor(() => {
      expect(authService.logoutUser).toHaveBeenCalledTimes(1);
      expect(screen.getByRole('heading', { name: /sign in to devopspilot/i })).toBeInTheDocument();
    });
  });
});
