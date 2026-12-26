from accounting.models import Company


class ActiveCompanyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.active_company = None
        if request.user.is_authenticated:
            company_id = request.session.get("active_company_id")
            if company_id is not None:
                request.active_company = Company.objects.filter(
                    pk=company_id, is_active=True
                ).first()
                if request.active_company is None:
                    request.session.pop("active_company_id", None)
        return self.get_response(request)
