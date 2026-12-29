import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import DashboardPage from '../pages/DashboardPage';

vi.mock('../utils/config', () => ({
  AUTH_REQUIRED: true,
}));

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ authRequired: true, user: { username: 'devops_owner' } }),
}));

vi.mock('../services/dashboardService', () => ({
  fetchDashboardOverview: vi.fn(),
  fetchDashboardActivities: vi.fn(),
}));

vi.mock('../services/healthService', () => ({
  fetchBackendHealth: vi.fn(),
  fetchDatabaseHealth: vi.fn(),
}));

import * as dashboardService from '../services/dashboardService';
import * as healthService from '../services/healthService';

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('loads real backend health and shows honest unavailable states', async () => {
    healthService.fetchBackendHealth.mockResolvedValue({
      status: 'healthy',
      environment: 'development',
      uptime_seconds: 45.2,
    });
    healthService.fetchDatabaseHealth.mockResolvedValue({
      status: 'healthy',
      connected: true,
      error: null,
    });
    dashboardService.fetchDashboardOverview.mockResolvedValue({
      backend_status: 'healthy',
      database_status: 'healthy',
      total_configured_integrations: 1,
      total_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Scheduled for Phase 6.', planned_phase: 'Phase 6' },
      successful_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Scheduled for Phase 6.', planned_phase: 'Phase 6' },
      failed_deployments: { value: null, status: 'data_unavailable', label: 'Data Unavailable', reason: 'Scheduled for Phase 6.', planned_phase: 'Phase 6' },
      running_containers: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Docker Engine integration scheduled for Phase 3.', planned_phase: 'Phase 3' },
      jenkins_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Jenkins REST API scheduled for Phase 2.', planned_phase: 'Phase 2' },
      aws_connection_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'AWS Boto3 scheduled for Phase 4.', planned_phase: 'Phase 4' },
      monitoring_status: { value: null, status: 'not_connected', label: 'Not Connected', reason: 'Prometheus/Grafana scheduled for Phase 5.', planned_phase: 'Phase 5' },
      integrations: [
        {
          integration_type: 'jenkins',
          display_name: 'Jenkins',
          configured: true,
          connection_status: 'not_connected',
          endpoint_url: 'https://jenkins.example.local',
          planned_phase: 'Phase 2',
        },
      ],
    });
    dashboardService.fetchDashboardActivities.mockResolvedValue([
      {
        id: 'act-1',
        activity_type: 'auth.owner_registered',
        description: "Initial owner account 'devops_owner' registered.",
        status: 'success',
        created_at: '2026-12-29T12:00:00Z',
      },
    ]);

    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Healthy')).toBeInTheDocument();
      expect(screen.getByText('Connected')).toBeInTheDocument();
      expect(screen.getByText('Total Deployments')).toBeInTheDocument();
      expect(screen.getByText('Jenkins Status')).toBeInTheDocument();
      expect(screen.getByText('AWS Connection Status')).toBeInTheDocument();
      expect(screen.getByText('Monitoring Status')).toBeInTheDocument();
      expect(screen.getByText("Initial owner account 'devops_owner' registered.")).toBeInTheDocument();
    });

    expect(screen.getAllByText('Data Unavailable').length).toBe(3);
    expect(screen.getAllByText('Not Connected').length).toBeGreaterThanOrEqual(4);
  });
});
