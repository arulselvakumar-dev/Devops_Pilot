# Frontend

**Stack:** React 18.3.1, Vite 6.0.7, JavaScript, Tailwind CSS 3.4.17, React Router 6.30.6, Axios 1.23.0, Lucide React 0.469.0, Vitest 2.1.8  
**Status:** Phase 1.5 — Foundation Stabilized (prepared module UIs; honest `Not Connected` / `Data Unavailable` / `Postponed` states)

## Responsibility

The `frontend/` directory hosts the decoupled Single Page Application (SPA) for DevOpsPilot. It communicates **exclusively** with the FastAPI backend over REST (`/api/v1/*`) using Axios with `withCredentials: true` (HttpOnly JWT cookie) and automatic `X-CSRF-Token` double-submit header attachment on mutating requests.

Security & honesty guarantees:

- No JWT tokens or API credentials stored in `localStorage`, `sessionStorage`, or `VITE_*` variables.
- No direct requests to Jenkins, Docker, AWS, GitHub, Prometheus, Alertmanager, Grafana, or Loki.
- Zero fabricated statistics, mock build logs, or fake connected states.

## Implemented Directory Layout

```text
frontend/
├── index.html
├── package.json
├── package-lock.json
├── vite.config.js
├── tailwind.config.js
├── postcss.config.js
├── .env.example
└── src/
    ├── main.jsx
    ├── index.css
    ├── App.jsx
    ├── utils/          (cookies.js, format.js)
    ├── services/       (api.js, authService.js, healthService.js, dashboardService.js, integrationService.js)
    ├── context/        (AuthContext.jsx)
    ├── components/     (ErrorBoundary.jsx, Layout.jsx, ModuleHeader.jsx, ProtectedRoute.jsx, StatusBadge.jsx, MetricCard.jsx, EmptyModuleView.jsx, LoadingSpinner.jsx)
    ├── pages/
    │   ├── LoginPage.jsx
    │   ├── RegisterPage.jsx
    │   ├── DashboardPage.jsx
    │   ├── DeploymentsPage.jsx
    │   ├── JenkinsPage.jsx
    │   ├── DockerPage.jsx
    │   ├── AwsPage.jsx
    │   ├── MonitoringPage.jsx
    │   ├── LogsPage.jsx
    │   ├── IntegrationsPage.jsx
    │   └── SettingsPage.jsx
    └── test/           (setup.js, auth.test.jsx, dashboard.test.jsx, integrations.test.jsx, navigation_and_errors.test.jsx)
```

## Local Setup & Run (Windows PowerShell)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

- Frontend URL: `http://localhost:5173`
- Backend API expected at: `http://localhost:8000/api/v1`

## Build & Test Commands

```powershell
cd frontend
npm test        # Vitest component tests
npm run build   # Production Vite build (outputs to dist/)
```

## Known Limitations & Future Tasks

- External integration pages (`Deployments`, `Jenkins`, `Docker`, `AWS Infrastructure`, `Monitoring`, `Logs`) are honest Phase 2–6 placeholder views until their backend adapters are implemented.
- **Integrations** page saves only non-secret endpoint metadata and secret *reference* names—connection status remains `Not Connected` in Phase 1.
- `VITE_AUTH_REQUIRED=false` (current default for database-free preview): opens directly to the **Overview Dashboard** and all module pages with zero fake data and zero `/auth/me` or database `503` console errors.
- Set `VITE_AUTH_REQUIRED=true` once PostgreSQL (`DATABASE_ENABLED=true`) is enabled on the backend to re-enable login/protected route enforcement.
- **Phase 2:** Live Jenkins Management UI and WebSocket console log streaming.
- **Phase 3:** Live Docker Management UI and allowlisted Command Execution Manager UI.
- **Phase 4:** Live AWS EC2 & ECR Management UI.
- **Phase 5:** Live Prometheus, Grafana, and Loki observability views.
- **Phase 6:** End-to-end Deployment orchestrator, history filters, and Troubleshooting Assistant UI.
