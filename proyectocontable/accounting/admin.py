from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from accounting.models import Account, Company, FiscalPeriod, JournalEntry, JournalLine
from accounting.services import post_journal_entry


class CompanyScopedAdminMixin:
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.active_company is None:
            return queryset.none()
        return queryset.filter(company=request.active_company)

    def has_add_permission(self, request):
        return request.active_company is not None and super().has_add_permission(request)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        active_company = request.active_company
        company_field = form.base_fields.get("company")
        if company_field is not None:
            company_field.queryset = (
                Company.objects.filter(pk=active_company.pk)
                if active_company
                else Company.objects.none()
            )
            company_field.initial = active_company.pk if active_company else None
            company_field.disabled = True

        parent_field = form.base_fields.get("parent")
        if parent_field is not None:
            parent_field.queryset = Account.objects.filter(
                company=active_company
            ) if active_company else Account.objects.none()

        period_field = form.base_fields.get("period")
        if period_field is not None:
            period_field.queryset = FiscalPeriod.objects.filter(
                company=active_company
            ) if active_company else FiscalPeriod.objects.none()
        return form

    def save_model(self, request, obj, form, change):
        obj.company = request.active_company
        super().save_model(request, obj, form, change)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ["name", "tax_id", "is_active"]
    search_fields = ["name", "tax_id"]
    list_filter = ["is_active"]


@admin.register(Account)
class AccountAdmin(CompanyScopedAdminMixin, admin.ModelAdmin):
    list_display = ["company", "code", "name", "account_type", "is_postable", "is_active"]
    list_filter = ["company", "account_type", "is_active"]
    search_fields = ["code", "name"]


@admin.register(FiscalPeriod)
class FiscalPeriodAdmin(CompanyScopedAdminMixin, admin.ModelAdmin):
    list_display = ["company", "name", "start_date", "end_date", "is_closed"]
    list_filter = ["company", "is_closed"]


class JournalLineInline(admin.TabularInline):
    model = JournalLine
    extra = 2

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "account":
            if request.active_company:
                kwargs["queryset"] = Account.objects.filter(
                    company=request.active_company,
                    is_active=True,
                    is_postable=True,
                )
            else:
                kwargs["queryset"] = Account.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.action(description="Contabilizar asientos seleccionados")
def post_selected_entries(modeladmin, request, queryset):
    posted_count = 0
    for entry in queryset:
        try:
            post_journal_entry(entry.pk)
        except ValidationError as error:
            modeladmin.message_user(
                request,
                f"Asiento {entry.number}: {'; '.join(error.messages)}",
                level=messages.ERROR,
            )
        else:
            posted_count += 1
    if posted_count:
        modeladmin.message_user(
            request,
            f"{posted_count} asiento(s) contabilizado(s).",
            level=messages.SUCCESS,
        )


@admin.register(JournalEntry)
class JournalEntryAdmin(CompanyScopedAdminMixin, admin.ModelAdmin):
    list_display = ["company", "number", "entry_date", "description", "status", "origin"]
    list_filter = ["company", "status", "origin", "period"]
    search_fields = ["number", "description", "source_reference"]
    readonly_fields = ["status", "posted_at", "created_at"]
    inlines = [JournalLineInline]
    actions = [post_selected_entries]

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj and obj.status == JournalEntry.Status.POSTED:
            readonly.extend(
                [
                    "company",
                    "period",
                    "number",
                    "entry_date",
                    "description",
                    "origin",
                    "source_reference",
                ]
            )
        return readonly

    def has_delete_permission(self, request, obj=None):
        if obj and obj.status == JournalEntry.Status.POSTED:
            return False
        return super().has_delete_permission(request, obj)

    def get_inline_instances(self, request, obj=None):
        if obj and obj.status == JournalEntry.Status.POSTED:
            return []
        return super().get_inline_instances(request, obj)
