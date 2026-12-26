from accounting.models import Company


def active_company_context(request):
    if request.user.is_authenticated and request.user.is_staff:
        companies = Company.objects.filter(is_active=True)
    else:
        companies = Company.objects.none()
    return {
        "active_company": getattr(request, "active_company", None),
        "available_companies": companies,
    }
