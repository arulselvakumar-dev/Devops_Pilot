import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import AwsPage from './pages/AwsPage';
import DashboardPage from './pages/DashboardPage';
import DeploymentsPage from './pages/DeploymentsPage';
import DockerPage from './pages/DockerPage';
import IntegrationsPage from './pages/IntegrationsPage';
import JenkinsPage from './pages/JenkinsPage';
import LoginPage from './pages/LoginPage';
import LogsPage from './pages/LogsPage';
import MonitoringPage from './pages/MonitoringPage';
import RegisterPage from './pages/RegisterPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/deployments" element={<DeploymentsPage />} />
        <Route path="/jenkins" element={<JenkinsPage />} />
        <Route path="/docker" element={<DockerPage />} />
        <Route path="/aws" element={<AwsPage />} />
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/integrations" element={<IntegrationsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
