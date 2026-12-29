import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../context/AuthContext';
import App from '../App';

vi.mock('../utils/config', () => ({
  AUTH_REQUIRED: false,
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
    environment: 'development',
    database_mode: 'postponed',
    uptime_seconds: 5.1,
  }),
  fetchDatabaseHealth: vi.fn(),
}));

vi.mock('../services/dashboardService', () => ({
  fetchDashboardOverview: vi.fn(),
  fetchDashboardActivities: vi.fn(),
}));

import * as authService from '../services/authService';
import * as dashboardService from '../services/dashboardService';
import * as healthService from '../services/healthService';

describe('Database-Free Preview Mode (VITE_AUTH_REQUIRED=false)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('opens directly to Dashboard without login redirect or DB API calls', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Platform Overview')).toBeInTheDocument();
      expect(screen.getByText('Preview Mode')).toBeInTheDocument();
      expect(screen.getByText('Disabled')).toBeInTheDocument();
      expect(screen.getByText('Healthy')).toBeInTheDocument();
    });

    expect(authService.fetchCurrentUser).not.toHaveBeenCalled();
    expect(healthService.fetchDatabaseHealth).not.toHaveBeenCalled();
    expect(dashboardService.fetchDashboardOverview).not.toHaveBeenCalled();
    expect(screen.getAllByText('Data Unavailable').length).toBe(3);
  });
});
