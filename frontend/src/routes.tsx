/**
 * GENERATED — react-router v7 route tree: one layout route (the shell)
 * over every route — the landing, sign-in, every public screen and the
 * gated member area alike. react-router v7 ships v6-future behaviour as
 * its own default; there is no future-flags object to configure here.
 *
 * Do not hand-edit the tree: add a screen through stapel.app-nav.json
 * and src/app.pages.ts, then regenerate.
 */
import { createBrowserRouter, Navigate, Outlet } from "react-router";
import type { RouteObject } from "react-router";
import { AppChrome } from "./chrome.generated.js";
import { ProtectedRoute } from "./ProtectedRoute.js";
import { AdminGate } from "./AdminGate.js";
import { AuthPanel, QrConfirmPanel } from "@stapel/auth-react/default";
import { RecordingsList } from "@stapel/recordings-react/default";
import { AdminAuditPanel, AdminUsersPanel, ServiceKeysPanel, SsoOrgsPanel, StaffRolesPanel } from "@stapel/auth-react/default/admin";
import { AdminSection } from "./AdminSection.js";
import { AppPage } from "./AppPage.js";
import { NotFoundPage, RouteErrorPage } from "./NotFoundPage.js";
import { SharedRecordingViewRoute } from "./pages/SharedRecordingViewRoute.js";
import { RecordingDetailPaneRoute } from "./pages/RecordingDetailPaneRoute.js";

export const routes: RouteObject[] = [
  {
    errorElement: <RouteErrorPage />,
    children: [
      {
        id: "stapel-shell",
        element: <AppChrome />,
        children: [
          { index: true, element: <Navigate to="/app" replace /> },
          { path: "/login", element: <AuthPanel /> },
          { path: "/qr-confirm", element: <ProtectedRoute><QrConfirmPanel /></ProtectedRoute> },
          { path: "/share/:linkToken", element: <SharedRecordingViewRoute /> },
          {
            path: "/app",
            element: (
              <ProtectedRoute>
                <Outlet />
              </ProtectedRoute>
            ),
            children: [
              { path: "recordings", element: <RecordingsList /> },
              { path: "recordings/:recordingId", element: <RecordingDetailPaneRoute /> },
              { path: "benchmark", element: <AppPage id="app.benchmark" /> },
              { path: "admin", element: <AdminGate><AdminSection /></AdminGate> },
              { path: "admin/sso", element: <AdminGate><SsoOrgsPanel /></AdminGate> },
              { path: "admin/service-keys", element: <AdminGate><ServiceKeysPanel /></AdminGate> },
              { path: "admin/staff-roles", element: <AdminGate><StaffRolesPanel /></AdminGate> },
              { path: "admin/create-account", element: <AdminGate><AdminUsersPanel /></AdminGate> },
              { path: "admin/auth-audit", element: <AdminGate><AdminAuditPanel /></AdminGate> },
            ],
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(routes);
