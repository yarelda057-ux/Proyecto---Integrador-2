from django.contrib import admin
from django.urls import include, path

from apps.dashboard.modules import module, reports
from apps.analytics.case_view import evaluate_case

urlpatterns = [
    path("evaluar-caso/", evaluate_case, name="evaluate_case"),
    path("modulos/<slug:slug>/", module, name="module"),
    path("reportes/", reports, name="reports"),
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("", include("apps.dashboard.urls")),
    path("retention/", include("apps.retention.urls")),
]

