from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounting.forms import FinancialReportFilterForm
from accounting.models import Company
from accounting.reporting import (
    financial_position,
    general_ledger,
    income_statement,
    journal_report,
    trial_balance,
)


REPORTS = {
    "financial-position": "Estado de situación financiera",
    "income-statement": "Estado de resultados",
    "trial-balance": "Balance de comprobación",
    "journal": "Libro diario",
    "ledger": "Libro mayor",
}


@staff_member_required
@require_POST
def switch_active_company(request):
    company_id = request.POST.get("company_id")
    if company_id:
        company = get_object_or_404(Company, pk=company_id, is_active=True)
        request.session["active_company_id"] = company.pk
        messages.success(request, f"Empresa activa: {company.name}")
    else:
        request.session.pop("active_company_id", None)
        messages.info(request, "No hay una empresa seleccionada.")

    next_url = request.POST.get("next", reverse("admin:index"))
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = reverse("admin:index")
    return redirect(next_url)


@staff_member_required
def financial_report(request, report_type):
    title = REPORTS.get(report_type)
    if title is None:
        raise Http404("Reporte no encontrado.")

    company = request.active_company
    form = FinancialReportFilterForm(
        request.GET or None,
        company=company,
        include_account=report_type == "ledger",
    )
    report = None
    is_valid = company is not None and form.is_bound and form.is_valid()
    if is_valid:
        period = form.cleaned_data["period"]
        if report_type == "financial-position":
            report = financial_position(company, period)
        elif report_type == "income-statement":
            report = income_statement(company, period)
        elif report_type == "trial-balance":
            report = trial_balance(company, period)
        elif report_type == "journal":
            report = journal_report(company, period)
        else:
            account = form.cleaned_data["account"]
            report = general_ledger(company, period, account)

    report_links = [
        {
            "title": report_title,
            "url": reverse("financial-report", kwargs={"report_type": key}),
        }
        for key, report_title in REPORTS.items()
    ]
    context = admin.site.each_context(request)
    context.update(
        {
            "title": title,
            "report_type": report_type,
            "form": form,
            "report": report,
            "active_company": company,
            "report_links": report_links,
            "selected_company": company if is_valid else None,
            "selected_period": form.cleaned_data.get("period") if is_valid else None,
        }
    )
    return render(request, "accounting/financial_report.html", context)
