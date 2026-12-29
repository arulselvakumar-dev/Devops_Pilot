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
  fetchBackendHealth: vi.fn(),
  fetchDatabaseHealth: vi.fn(),
}));

vi.mock('../services/dashboardService', () => ({
  fetchDashboardOverview: vi.fn(),
  fetchDashboardActivities: vi.fn(),
}));

vi.mock('../services/platformService', () => ({
  getJenkinsConfig: vi.fn().mockResolvedValue({ config: { url: '', username: '', status: 'not_configured', has_secret: false }, storage: { notice: 'In-memory mode' } }),
  getDockerConfig: vi.fn().mockResolvedValue({ config: { url: '', status: 'not_configured' } }),
  listAllowedCommands: vi.fn().mockResolvedValue({ commands: [{ command_id: 'docker_ps', display: 'docker ps', requires_target: false, destructive: false }] }),
  getCommandHistory: vi.fn().mockResolvedValue({ history: [] }),
  getAwsConfig: vi.fn().mockResolvedValue({ config: { region: 'ap-south-1', profile: '', status: 'not_configured' } }),
  getMonitoringConfigs: vi.fn().mockResolvedValue({ prometheus: { status: 'not_configured' }, grafana: { status: 'not_configured' }, alertmanager: { status: 'not_configured' } }),
  getLokiConfig: vi.fn().mockResolvedValue({ config: { url: '', status: 'not_configured' } }),
  listDeployments: vi.fn().mockResolvedValue({ deployments: [], storage: { notice: 'In-memory mode' } }),
  listTroubleshootCategories: vi.fn().mockResolvedValue({ categories: [{ category: 'jenkins', summary: 'Jenkins failure' }] }),
  listRuntimeConfigs: vi.fn().mockResolvedValue({ configs: [], storage: { notice: 'In-memory mode' } }),
}));

import * as authService from '../services/authService';
import * as dashboardService from '../services/dashboardService';
import * as healthService from '../services/healthService';

function renderApp(initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe('Navigation, Interactive Modules, and Error Resilience', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows offline backend indicator honestly on login page without crashing', async () => {
    authService.fetchCurrentUser.mockRejectedValue({ code: 'ERR_NETWORK' });
    healthService.fetchBackendHealth.mockRejectedValue({ code: 'ERR_NETWORK' });
    healthService.fetchDatabaseHealth.mockRejectedValue({ code: 'ERR_NETWORK' });

    renderApp('/login');

    await waitFor(() => {
      expect(screen.getByText('Offline')).toBeInTheDocument();
      expect(screen.getByText('Unavailable')).toBeInTheDocument();
    });
  });

  it('shows postponed PostgreSQL notice on login page when DATABASE_ENABLED=false', async () => {
    authService.fetchCurrentUser.mockRejectedValue({ response: { status: 503 } });
    healthService.fetchBackendHealth.mockResolvedValue({
      status: 'healthy',
      database_mode: 'postponed',
    });
    healthService.fetchDatabaseHealth.mockRejectedValue({
      response: {
        status: 503,
        data: { status: 'not_configured', database_mode: 'postponed' },
      },
    });

    renderApp('/login');

    await waitFor(() => {
      expect(screen.getByText('Online')).toBeInTheDocument();
      expect(screen.getByText('Postponed')).toBeInTheDocument();
      expect(screen.getByText(/DATABASE_ENABLED=false/i)).toBeInTheDocument();
    });
  });

  it('navigates across all interactive DevOps module pages cleanly', async () => {
    const user = userEvent.setup();
    authService.fetchCurrentUser.mockResolvedValue({
      id: 'owner-1',
      username: 'devops_owner',
      email: 'owner@devopspilot.com',
      is_active: true,
      created_at: '2026-12-29T00:00:00Z',
    });
    healthService.fetchBackendHealth.mockResolvedValue({
      status: 'healthy',
      environment: 'development',
      database_mode: 'postgresql',
      uptime_seconds: 10,
    });
    healthService.fetchDatabaseHealth.mockResolvedValue({
      status: 'healthy',
      connected: true,
      database_mode: 'postgresql',
    });
    dashboardService.fetchDashboardOverview.mockResolvedValue({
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
    });
    dashboardService.fetchDashboardActivities.mockResolvedValue([]);

    renderApp('/');

    await waitFor(() => {
      expect(screen.getByText('Platform Overview')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /^jenkins$/i }));
    await waitFor(() => {
      expect(screen.getByText('Jenkins Connection Configuration')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /^docker$/i }));
    await waitFor(() => {
      expect(screen.getByText('Command Execution Manager')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /aws infrastructure/i }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /amazon ecr/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /^monitoring$/i }));
    await waitFor(() => {
      expect(screen.getByText('CPU Utilization')).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: /Grafana Dashboards/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /^logs$/i }));
    await waitFor(() => {
      expect(screen.getByText('No centralized logs returned')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /^deployments$/i }));
    await waitFor(() => {
      expect(screen.getByText('Trigger Validated Deployment')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /troubleshooting assistant/i })).toBeInTheDocument();
    });
  });
});
