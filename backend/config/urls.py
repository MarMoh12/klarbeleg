from django.urls import include, path, re_path

from config.views import health, not_found, single_page_app

urlpatterns = [
    path("api/health/", health),
    path("api/", include("workspaces.urls")),
    path("api/", include("invoices.urls")),
    path("api/", include("demo.urls")),
    path("api/", include("approvals.urls")),
    path("api/", include("mails.urls")),
    path("api/", include("exports.urls")),
    re_path(r"^api/", not_found),
    re_path(r"^(?!assets/|static/).*$", single_page_app),
]
