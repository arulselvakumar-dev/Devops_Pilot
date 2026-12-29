import { apiClient } from './api';

export async function listIntegrations() {
  const { data } = await apiClient.get('/integrations');
  return data;
}

export async function saveIntegration(payload) {
  const { data } = await apiClient.post('/integrations', payload);
  return data;
}

export async function deleteIntegration(id) {
  await apiClient.delete(`/integrations/${id}`);
}
