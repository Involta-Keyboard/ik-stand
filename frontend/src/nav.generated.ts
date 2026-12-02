/**
 * GENERATED — do not hand-edit (stapel.composition.json `navigation.resolved.generated`
 * holds its hash). The nav data of this app: every installed pair's mirrored
 * nav manifest, the container's own sections and the project's own pages
 * (stapel.app-nav.json, project root). Add a screen of your own by adding an
 * entry there and a binding in src/app.pages.ts, then regenerate.
 */
import type { PackageNavManifest } from "@stapel/core";
import type { NavOverridesFile, ResolvedNavEntry } from "@stapel/shell-react";
import { resolveMemberNav, resolvePublicNav } from "@stapel/shell-react";
import stapelNavOverrides from "../stapel.nav.json";

export const INSTALLED_NAV_MANIFESTS: readonly PackageNavManifest[] = [
  {
    "package": "@stapel/auth-react",
    "version": "0.28.1",
    "entries": [
      {
        "id": "auth.login",
        "labelKey": "auth.nav.login",
        "icon": "LoginOutlined",
        "route": {
          "path": "/login"
        },
        "component": {
          "export": "AuthPanel",
          "subpath": "default"
        },
        "placement": {
          "level": "top"
        },
        "menuVisibleDefault": false,
        "requiresAuth": false,
        "order": 0
      },
      {
        "id": "auth.qr_confirm",
        "labelKey": "auth.nav.qr_confirm",
        "icon": "QrcodeOutlined",
        "route": {
          "path": "/qr-confirm"
        },
        "component": {
          "export": "QrConfirmPanel",
          "subpath": "default"
        },
        "placement": {
          "level": "top"
        },
        "menuVisibleDefault": false,
        "requiresAuth": true,
        "surface": "public",
        "order": 1
      },
      {
        "id": "auth.security",
        "labelKey": "auth.nav.security",
        "icon": "SafetyCertificateOutlined",
        "route": {
          "path": "security"
        },
        "component": {
          "export": "SecuritySettings",
          "subpath": "default"
        },
        "placement": {
          "level": "submenu",
          "parentId": "profiles.settings"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "order": 10
      },
      {
        "id": "admin.sso_orgs",
        "labelKey": "auth.nav.admin_sso",
        "icon": "AppstoreOutlined",
        "route": {
          "path": "sso"
        },
        "component": {
          "export": "SsoOrgsPanel",
          "subpath": "default/admin"
        },
        "placement": {
          "level": "submenu",
          "parentId": "admin.root"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 40
      },
      {
        "id": "admin.service_keys",
        "labelKey": "auth.nav.admin_service_keys",
        "icon": "SafetyCertificateOutlined",
        "route": {
          "path": "service-keys"
        },
        "component": {
          "export": "ServiceKeysPanel",
          "subpath": "default/admin"
        },
        "placement": {
          "level": "submenu",
          "parentId": "admin.root"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 41
      },
      {
        "id": "admin.staff_roles",
        "labelKey": "auth.nav.admin_staff_roles",
        "icon": "UserOutlined",
        "route": {
          "path": "staff-roles"
        },
        "component": {
          "export": "StaffRolesPanel",
          "subpath": "default/admin"
        },
        "placement": {
          "level": "submenu",
          "parentId": "admin.root"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 42
      },
      {
        "id": "admin.users_create",
        "labelKey": "auth.nav.admin_users",
        "icon": "PlusOutlined",
        "route": {
          "path": "create-account"
        },
        "component": {
          "export": "AdminUsersPanel",
          "subpath": "default/admin"
        },
        "placement": {
          "level": "submenu",
          "parentId": "admin.root"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 43
      },
      {
        "id": "admin.auth_audit",
        "labelKey": "auth.nav.admin_audit",
        "icon": "AuditOutlined",
        "route": {
          "path": "auth-audit"
        },
        "component": {
          "export": "AdminAuditPanel",
          "subpath": "default/admin"
        },
        "placement": {
          "level": "submenu",
          "parentId": "admin.root"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 44
      }
    ]
  },
  {
    "package": "@stapel/recordings-react",
    "version": "0.11.2",
    "entries": [
      {
        "id": "recordings.list",
        "labelKey": "recordings.list.heading",
        "icon": "FolderOpenOutlined",
        "route": {
          "path": "recordings"
        },
        "component": {
          "export": "RecordingsList",
          "subpath": "default"
        },
        "placement": {
          "level": "top"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 40
      },
      {
        "id": "recordings.detail",
        "labelKey": "recordings.detail.heading",
        "icon": "ProfileOutlined",
        "route": {
          "path": ":recordingId"
        },
        "component": {
          "export": "RecordingDetailPane",
          "subpath": "default"
        },
        "placement": {
          "level": "submenu",
          "parentId": "recordings.list"
        },
        "menuVisibleDefault": false,
        "requiresAuth": true,
        "surface": "member",
        "order": 41
      },
      {
        "id": "share.view",
        "labelKey": "recordings.share.heading",
        "icon": "AppstoreOutlined",
        "route": {
          "path": "share/:linkToken"
        },
        "component": {
          "export": "SharedRecordingView",
          "subpath": "default"
        },
        "placement": {
          "level": "top"
        },
        "menuVisibleDefault": false,
        "requiresAuth": false,
        "surface": "public",
        "order": 90
      }
    ]
  },
  {
    "package": "app",
    "version": "0.0.0",
    "entries": [
      {
        "id": "admin.root",
        "labelKey": "shell.nav.admin",
        "icon": "AuditOutlined",
        "route": {
          "path": "admin"
        },
        "component": {
          "export": "AdminSection",
          "subpath": "."
        },
        "placement": {
          "level": "top"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 110
      },
      {
        "id": "app.benchmark",
        "labelKey": "app.benchmark",
        "icon": "OrderedListOutlined",
        "route": {
          "path": "benchmark"
        },
        "component": {
          "export": "AppPage",
          "subpath": "."
        },
        "placement": {
          "level": "top"
        },
        "menuVisibleDefault": true,
        "requiresAuth": true,
        "surface": "member",
        "order": 45
      }
    ]
  }
] as const;

/** Every routed destination's absolute address, as src/routes.tsx mounts it. */
export const NAV_PATHS: Readonly<Record<string, string>> = {
  "admin.auth_audit": "/app/admin/auth-audit",
  "admin.root": "/app/admin",
  "admin.service_keys": "/app/admin/service-keys",
  "admin.sso_orgs": "/app/admin/sso",
  "admin.staff_roles": "/app/admin/staff-roles",
  "admin.users_create": "/app/admin/create-account",
  "app.benchmark": "/app/benchmark",
  "auth.login": "/login",
  "auth.qr_confirm": "/qr-confirm",
  "recordings.detail": "/app/recordings/:recordingId",
  "recordings.list": "/app/recordings",
  "share.view": "/share/:linkToken"
};

const overrides = stapelNavOverrides as NavOverridesFile;

function anchor(entries: readonly ResolvedNavEntry[]): readonly ResolvedNavEntry[] {
  return entries.map((entry) => ({
    ...entry,
    linkPath: NAV_PATHS[entry.id] ?? entry.linkPath,
    ...(entry.children !== undefined ? { children: anchor(entry.children) } : {}),
  }));
}

/** What an anonymous visitor may be shown. */
export const RESOLVED_NAV_PUBLIC: readonly ResolvedNavEntry[] = anchor(
  resolvePublicNav(INSTALLED_NAV_MANIFESTS, overrides)
);

/** What a signed-in member is shown. */
export const RESOLVED_NAV_MEMBER: readonly ResolvedNavEntry[] = anchor(
  resolveMemberNav(INSTALLED_NAV_MANIFESTS, overrides)
);

/** What the shell shows a guest: a guest sees the public destinations only. */
export const RESOLVED_NAV_GUEST: readonly ResolvedNavEntry[] = RESOLVED_NAV_PUBLIC;

/** The member tree under its older name. */
export const RESOLVED_NAV: readonly ResolvedNavEntry[] = RESOLVED_NAV_MEMBER;
