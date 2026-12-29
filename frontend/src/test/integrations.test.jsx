import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import IntegrationsPage from '../pages/IntegrationsPage';

vi.mock('../utils/config', () => ({
  AUTH_REQUIRED: false,
}));

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ authRequired: false }),
}));

vi.mock('../services/platformService', () => ({
  listRuntimeConfigs: vi.fn(),
  updateRuntimeConfig: vi.fn(),
}));

import * as platformService from '../services/platformService';

describe('IntegrationsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('displays all eight integration cards from runtime store without leaking secrets', async () => {
    platformService.listRuntimeConfigs.mockResolvedValue({
      storage: {
        storage_mode: 'in_memory',
        persistent: false,
        notice: 'Database Disabled (In-Memory Development Mode): data clears on restart.',
      },
      configs: [
        { service: 'jenkins', url: 'https://jenkins.example.local', status: 'disconnected', has_secret: true },
        { service: 'docker', url: null, status: 'not_configured', has_secret: false },
        { service: 'aws', region: 'ap-south-1', status: 'disconnected', has_secret: false },
        { service: 'github', url: 'https://api.github.com', status: 'not_configured', has_secret: false },
        { service: 'prometheus', url: null, status: 'not_configured', has_secret: false },
        { service: 'grafana', url: null, status: 'not_configured', has_secret: false },
        { service: 'alertmanager', url: null, status: 'not_configured', has_secret: false },
        { service: 'loki', url: null, status: 'not_configured', has_secret: false },
      ],
    });

    render(<IntegrationsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Jenkins' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Docker' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'AWS' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'GitHub' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Prometheus' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Grafana' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Alertmanager' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Grafana Loki' })).toBeInTheDocument();
    });

    expect(screen.getByText('Configured (hidden)')).toBeInTheDocument();
    expect(screen.getByText(/In-Memory Development Mode/i)).toBeInTheDocument();
  });
});
