import { apiClient } from './api';

export async function fetchRegistrationStatus() {
  const { data } = await apiClient.get('/auth/registration-status');
  return data;
}

export async function registerOwner({ username, email, password }) {
  const { data } = await apiClient.post('/auth/register', {
    username,
    email,
    password,
  });
  return data;
}

export async function loginUser({ email, password }) {
  const { data } = await apiClient.post('/auth/login', { email, password });
  return data;
}

export async function logoutUser() {
  const { data } = await apiClient.post('/auth/logout');
  return data;
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get('/auth/me');
  return data;
}
