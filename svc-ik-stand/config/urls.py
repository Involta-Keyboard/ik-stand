from django.conf import settings
from django.conf.urls import include
from django.contrib import admin
from django.urls import path
from stapel_core.django import get_admin_logout_urlpattern, get_health_urls, setup_centralized_admin_login
from stapel_core.django.api.routers import OptionalSlashRouter
from stapel_core.django.openapi.mcp import build_mcp_schema_view
from stapel_core.django.openapi.swagger import get_dev_urls

from .schema_health import register_schema_check

url_prefix = settings.URL_PREFIX
service_name = settings.SERVICE_NAME

# Schema drift on /api/health/ (named, non-critical) and /api/metrics/. A
# service that is up on a schema behind its code is invisible without this.
register_schema_check()

admin.site.site_header = f"{service_name} Admin"
admin.site.site_title = f"{service_name} Admin"
admin.site.index_title = f"{service_name} Admin — v{settings.APP_VERSION_NUMBER}"

auth_prefix = getattr(settings, "STAPEL_AUTH_SERVICE_PREFIX", "")
if auth_prefix:
    setup_centralized_admin_login(admin.site, auth_service_prefix=auth_prefix)

router = OptionalSlashRouter()

mcp_schema_view = build_mcp_schema_view(
    title="Involta Keyboard Stand API",
    description="Involta Keyboard Stand service API",
    version="1.0.0",
)

urlpatterns = [
    *get_health_urls(url_prefix),
    *([get_admin_logout_urlpattern(url_prefix, auth_prefix)] if auth_prefix else []),
    path("auth/api/", include("stapel_auth.urls")),
    path("cdn/api/", include("stapel_cdn.urls")),
    path("agent/", include("stapel_agent.urls")),
    path("docs/", include("stapel_docs.urls")),
    path("recordings/", include("stapel_recordings.urls")),
    path(f"{url_prefix}api/", include(router.urls)),
    path(f"{url_prefix}api/", include("apps.ik_stand.urls")),
    path(f"{url_prefix}admin/", admin.site.urls),
    *get_dev_urls(url_prefix, mcp_schema_view),
]
