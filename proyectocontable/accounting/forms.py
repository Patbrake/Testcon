from django import forms

from accounting.models import Account, FiscalPeriod


class FinancialReportFilterForm(forms.Form):
    period = forms.ModelChoiceField(
        queryset=FiscalPeriod.objects.none(), label="Período contable"
    )
    account = forms.ModelChoiceField(
        queryset=Account.objects.none(),
        label="Cuenta",
        required=False,
    )

    def __init__(self, *args, company=None, include_account=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company
        if company is not None:
            self.fields["period"].queryset = FiscalPeriod.objects.filter(
                company=company
            )
            self.fields["account"].queryset = Account.objects.filter(
                company=company, is_postable=True
            )
        self.fields["account"].required = include_account

    def clean(self):
        cleaned_data = super().clean()
        period = cleaned_data.get("period")
        account = cleaned_data.get("account")
        company = self.company
        if company and period and period.company_id != company.pk:
            self.add_error("period", "El período debe pertenecer a la empresa activa.")
        if company and account and account.company_id != company.pk:
            self.add_error("account", "La cuenta debe pertenecer a la empresa activa.")
        return cleaned_data
