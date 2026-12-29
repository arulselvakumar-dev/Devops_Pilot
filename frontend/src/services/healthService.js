import { apiClient } from './api';

export async function fetchBackendHealth() {
  const { data } = await apiClient.get('/health');
  return data;
}

export async function fetchDatabaseHealth() {
  const { data } = await apiClient.get('/health/database');
  return data;
}
