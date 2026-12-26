from django.urls import path

from accounting.views import financial_report


urlpatterns = [
    path("<slug:report_type>/", financial_report, name="financial-report"),
]
