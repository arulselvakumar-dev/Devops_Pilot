import { apiClient } from './api';

export async function fetchDashboardOverview() {
  const { data } = await apiClient.get('/dashboard/overview');
  return data;
}

export async function fetchDashboardActivities(limit = 20) {
  const { data } = await apiClient.get('/dashboard/activities', {
    params: { limit },
  });
  return data;
}
