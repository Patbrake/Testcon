from django.contrib import admin
from django.urls import include, path

from accounting.views import switch_active_company

urlpatterns = [
    path(
        "admin/company/switch/",
        switch_active_company,
        name="switch-active-company",
    ),
    path("admin/", admin.site.urls),
    path("reportes/", include("accounting.urls")),
]
