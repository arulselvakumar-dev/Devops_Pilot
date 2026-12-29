import { apiClient } from './api';

// --- Runtime Storage & Configs (No-DB Mode) ---
export const getStorageStatus = async () => (await apiClient.get('/runtime/storage')).data;
export const listRuntimeConfigs = async () => (await apiClient.get('/runtime/configs')).data;
export const updateRuntimeConfig = async (service, payload) =>
  (await apiClient.put(`/runtime/configs/${service}`, payload)).data;
export const listRuntimeActivities = async (limit = 20) =>
  (await apiClient.get('/runtime/activities', { params: { limit } })).data;

// --- Phase 2: Jenkins ---
export const getJenkinsConfig = async () => (await apiClient.get('/jenkins/config')).data;
export const saveJenkinsConfig = async (payload) => (await apiClient.put('/jenkins/config', payload)).data;
export const testJenkins = async () => (await apiClient.post('/jenkins/test')).data;
export const listJenkinsJobs = async () => (await apiClient.get('/jenkins/jobs')).data;
export const getJenkinsJob = async (jobName) =>
  (await apiClient.get(`/jenkins/jobs/${encodeURIComponent(jobName)}`)).data;
export const triggerJenkinsBuild = async (jobName, parameters = null) =>
  (await apiClient.post(`/jenkins/jobs/${encodeURIComponent(jobName)}/build`, parameters ? { parameters } : {})).data;
export const pollJenkinsQueue = async (queueId) =>
  (await apiClient.get(`/jenkins/queue/${queueId}`)).data;
export const getJenkinsBuild = async (jobName, buildNumber) =>
  (await apiClient.get(`/jenkins/jobs/${encodeURIComponent(jobName)}/builds/${buildNumber}`)).data;
export const getJenkinsConsole = async (jobName, buildNumber, start = 0) =>
  (await apiClient.get(`/jenkins/jobs/${encodeURIComponent(jobName)}/builds/${buildNumber}/console`, { params: { start } })).data;

// --- Phase 2: GitHub ---
export const getGithubConfig = async () => (await apiClient.get('/github/config')).data;
export const saveGithubConfig = async (payload) => (await apiClient.put('/github/config', payload)).data;
export const testGithub = async () => (await apiClient.post('/github/test')).data;
export const listGithubRepos = async () => (await apiClient.get('/github/repos')).data;
export const listGithubBranches = async (owner, repo) =>
  (await apiClient.get(`/github/repos/${owner}/${repo}/branches`)).data;

// --- Phase 3: Docker & Commands ---
export const getDockerConfig = async () => (await apiClient.get('/docker/config')).data;
export const saveDockerConfig = async (payload) => (await apiClient.put('/docker/config', payload)).data;
export const testDocker = async () => (await apiClient.post('/docker/test')).data;
export const listDockerContainers = async () => (await apiClient.get('/docker/containers')).data;
export const inspectDockerContainer = async (id) => (await apiClient.get(`/docker/containers/${id}`)).data;
export const createDockerContainer = async (payload) => (await apiClient.post('/docker/containers', payload)).data;
export const dockerContainerAction = async (id, action, confirm = false) =>
  (await apiClient.post(`/docker/containers/${id}/action`, { action, confirm })).data;
export const getDockerContainerLogs = async (id, tail = 200) =>
  (await apiClient.get(`/docker/containers/${id}/logs`, { params: { tail } })).data;
export const getDockerContainerStats = async (id) => (await apiClient.get(`/docker/containers/${id}/stats`)).data;
export const listDockerImages = async () => (await apiClient.get('/docker/images')).data;
export const pullDockerImage = async (repository, tag = 'latest') =>
  (await apiClient.post('/docker/images/pull', { repository, tag })).data;
export const buildDockerImage = async (build_path, tag, confirm = false) =>
  (await apiClient.post('/docker/images/build', { build_path, tag, confirm })).data;
export const removeDockerImage = async (id, confirm = false) =>
  (await apiClient.delete(`/docker/images/${encodeURIComponent(id)}`, { params: { confirm } })).data;
export const listDockerNetworks = async () => (await apiClient.get('/docker/networks')).data;
export const listDockerVolumes = async () => (await apiClient.get('/docker/volumes')).data;

export const listAllowedCommands = async () => (await apiClient.get('/commands/allowed')).data;
export const executeCommand = async (payload) => (await apiClient.post('/commands/execute', payload)).data;
export const getCommandHistory = async (limit = 30) =>
  (await apiClient.get('/commands/history', { params: { limit } })).data;

// --- Phase 4: AWS ---
export const getAwsConfig = async () => (await apiClient.get('/aws/config')).data;
export const saveAwsConfig = async (payload) => (await apiClient.put('/aws/config', payload)).data;
export const testAws = async () => (await apiClient.post('/aws/test')).data;
export const listEc2Instances = async () => (await apiClient.get('/aws/ec2/instances')).data;
export const ec2InstanceAction = async (instanceId, action, confirm = false) =>
  (await apiClient.post(`/aws/ec2/instances/${instanceId}/action`, { action, confirm })).data;
export const listEcrRepositories = async () => (await apiClient.get('/aws/ecr/repositories')).data;
export const listEcrImages = async (repoName) =>
  (await apiClient.get(`/aws/ecr/repositories/${encodeURIComponent(repoName)}/images`)).data;

// --- Phase 5: Monitoring & Logs ---
export const getMonitoringConfigs = async () => (await apiClient.get('/monitoring/configs')).data;
export const savePrometheusConfig = async (url) => (await apiClient.put('/monitoring/prometheus/config', { url })).data;
export const testPrometheus = async () => (await apiClient.post('/monitoring/prometheus/test')).data;
export const getPrometheusMetrics = async () => (await apiClient.get('/monitoring/prometheus/metrics')).data;
export const getPrometheusRange = async (metric, minutes = 60) =>
  (await apiClient.get('/monitoring/prometheus/range', { params: { metric, minutes } })).data;
export const saveGrafanaConfig = async (payload) => (await apiClient.put('/monitoring/grafana/config', payload)).data;
export const testGrafana = async () => (await apiClient.post('/monitoring/grafana/test')).data;
export const listGrafanaDashboards = async () => (await apiClient.get('/monitoring/grafana/dashboards')).data;
export const saveAlertmanagerConfig = async (url) => (await apiClient.put('/monitoring/alertmanager/config', { url })).data;
export const testAlertmanager = async () => (await apiClient.post('/monitoring/alertmanager/test')).data;
export const listAlerts = async () => (await apiClient.get('/monitoring/alertmanager/alerts')).data;

export const getLokiConfig = async () => (await apiClient.get('/logs/config')).data;
export const saveLokiConfig = async (url) => (await apiClient.put('/logs/config', { url })).data;
export const testLoki = async () => (await apiClient.post('/logs/test')).data;
export const queryLokiLogs = async (logql, minutes = 60, limit = 100) =>
  (await apiClient.get('/logs/query', { params: { logql, minutes, limit } })).data;

// --- Phase 6: Deployments & Troubleshooting ---
export const listDeployments = async () => (await apiClient.get('/deployments')).data;
export const executeDeployment = async (payload) => (await apiClient.post('/deployments/execute', payload)).data;
export const rollbackDeployment = async (id, confirm = false) =>
  (await apiClient.post(`/deployments/${id}/rollback`, { confirm })).data;
export const listTroubleshootCategories = async () => (await apiClient.get('/troubleshooting/categories')).data;
export const analyzeIssue = async (error_text, category = null) =>
  (await apiClient.post('/troubleshooting/analyze', { error_text, category })).data;
