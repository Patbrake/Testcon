from datetime import date
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from accounting.models import Account, Company, FiscalPeriod, JournalEntry, JournalLine
from accounting.reporting import financial_position, income_statement, trial_balance
from accounting.services import post_journal_entry


class PostJournalEntryTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Servicios de prueba")
        self.period = FiscalPeriod.objects.create(
            company=self.company,
            name="2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.cash = Account.objects.create(
            company=self.company,
            code="1101",
            name="Banco",
            account_type=Account.AccountType.ASSET,
        )
        self.income = Account.objects.create(
            company=self.company,
            code="4101",
            name="Ingresos por servicios",
            account_type=Account.AccountType.INCOME,
        )
        self.entry = JournalEntry.objects.create(
            company=self.company,
            period=self.period,
            number="AS-001",
            entry_date=date(2026, 1, 1),
            description="Cobro de servicio",
        )

    def add_balanced_lines(self):
        JournalLine.objects.create(
            entry=self.entry, account=self.cash, debit=Decimal("100.00")
        )
        JournalLine.objects.create(
            entry=self.entry, account=self.income, credit=Decimal("100.00")
        )

    def test_posts_balanced_entry(self):
        self.add_balanced_lines()

        posted = post_journal_entry(self.entry.pk)

        self.assertEqual(posted.status, JournalEntry.Status.POSTED)
        self.assertIsNotNone(posted.posted_at)

    def test_rejects_unbalanced_entry(self):
        JournalLine.objects.create(
            entry=self.entry, account=self.cash, debit=Decimal("100.00")
        )
        JournalLine.objects.create(
            entry=self.entry, account=self.income, credit=Decimal("90.00")
        )

        with self.assertRaises(ValidationError):
            post_journal_entry(self.entry.pk)

        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, JournalEntry.Status.DRAFT)

    def test_rejects_account_from_another_company(self):
        other_company = Company.objects.create(name="Otra empresa")
        other_account = Account.objects.create(
            company=other_company,
            code="1101",
            name="Banco ajeno",
            account_type=Account.AccountType.ASSET,
        )
        JournalLine.objects.create(
            entry=self.entry, account=other_account, debit=Decimal("100.00")
        )
        JournalLine.objects.create(
            entry=self.entry, account=self.income, credit=Decimal("100.00")
        )

        with self.assertRaises(ValidationError):
            post_journal_entry(self.entry.pk)

    def test_rejects_closed_period(self):
        self.add_balanced_lines()
        self.period.is_closed = True
        self.period.save(update_fields=["is_closed"])

        with self.assertRaises(ValidationError):
            post_journal_entry(self.entry.pk)


class FinancialReportsTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Servicios Reporte")
        self.period = FiscalPeriod.objects.create(
            company=self.company,
            name="2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.cash = Account.objects.create(
            company=self.company,
            code="1101",
            name="Banco",
            account_type=Account.AccountType.ASSET,
        )
        self.income = Account.objects.create(
            company=self.company,
            code="4101",
            name="Ingresos por servicios",
            account_type=Account.AccountType.INCOME,
        )
        self.expense = Account.objects.create(
            company=self.company,
            code="6101",
            name="Gastos operativos",
            account_type=Account.AccountType.EXPENSE,
        )
        self._post_entry(
            "AS-001",
            [
                (self.cash, Decimal("150.00"), Decimal("0.00")),
                (self.income, Decimal("0.00"), Decimal("150.00")),
            ],
        )
        self._post_entry(
            "AS-002",
            [
                (self.expense, Decimal("50.00"), Decimal("0.00")),
                (self.cash, Decimal("0.00"), Decimal("50.00")),
            ],
        )
        self.user = get_user_model().objects.create_user(
            username="report-user",
            password="test-password",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.user)
        session = self.client.session
        session["active_company_id"] = self.company.pk
        session.save()

    def _post_entry(self, number, lines):
        entry = JournalEntry.objects.create(
            company=self.company,
            period=self.period,
            number=number,
            entry_date=date(2026, 1, 10),
            description=number,
        )
        for account, debit, credit in lines:
            JournalLine.objects.create(
                entry=entry, account=account, debit=debit, credit=credit
            )
        post_journal_entry(entry.pk)

    def _report_url(self, report_type, **extra):
        params = {
            "period": self.period.pk,
            **extra,
        }
        return f"{reverse('financial-report', args=[report_type])}?{urlencode(params)}"

    def test_admin_dashboard_contains_financial_reports_menu(self):
        response = self.client.get(reverse("admin:index"))

        self.assertContains(response, "Empresa activa:")
        self.assertContains(response, self.company.name)
        self.assertContains(response, "active-company-select")
        self.assertContains(response, "Estado de situación financiera")
        self.assertContains(response, "Estado de resultados")
        self.assertContains(response, "Balance de comprobación")
        self.assertContains(response, "Libro diario")
        self.assertContains(response, "Libro mayor")

    def test_admin_lists_are_limited_to_the_active_company(self):
        other_company = Company.objects.create(name="Empresa ajena")
        other_account = Account.objects.create(
            company=other_company,
            code="1101",
            name="Cuenta de otra empresa",
            account_type=Account.AccountType.ASSET,
        )

        response = self.client.get(reverse("admin:accounting_account_changelist"))

        self.assertContains(response, self.cash.name)
        self.assertNotContains(response, other_account.name)

    def test_admin_forces_new_account_into_the_active_company(self):
        other_company = Company.objects.create(name="Empresa no seleccionada")
        response = self.client.post(
            reverse("admin:accounting_account_add"),
            {
                "company": other_company.pk,
                "code": "1199",
                "name": "Cuenta guardada en empresa activa",
                "account_type": Account.AccountType.ASSET,
                "parent": "",
                "is_postable": "on",
                "is_active": "on",
                "_save": "Guardar",
            },
        )

        self.assertEqual(response.status_code, 302)
        created = Account.objects.get(code="1199")
        self.assertEqual(created.company, self.company)

    def test_switch_company_updates_session_context(self):
        other_company = Company.objects.create(name="Empresa seleccionable")
        other_account = Account.objects.create(
            company=other_company,
            code="1190",
            name="Cuenta de empresa seleccionada",
            account_type=Account.AccountType.ASSET,
        )
        response = self.client.post(
            reverse("switch-active-company"),
            {
                "company_id": other_company.pk,
                "next": reverse("admin:index"),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["active_company_id"], other_company.pk
        )
        response = self.client.get(reverse("admin:accounting_account_changelist"))
        self.assertContains(response, other_account.name)
        self.assertNotContains(response, self.cash.name)

    def test_cannot_add_company_scoped_records_without_selection(self):
        session = self.client.session
        session.pop("active_company_id")
        session.save()

        response = self.client.get(reverse("admin:accounting_account_add"))

        self.assertEqual(response.status_code, 403)

    def test_all_report_pages_render_for_selected_period(self):
        report_types = (
            "financial-position",
            "income-statement",
            "trial-balance",
            "journal",
            "ledger",
        )
        for report_type in report_types:
            extra = {"account": self.cash.pk} if report_type == "ledger" else {}
            response = self.client.get(self._report_url(report_type, **extra))
            with self.subTest(report_type=report_type):
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, self.period.name)

    def test_trial_balance_excludes_drafts_and_balances(self):
        draft = JournalEntry.objects.create(
            company=self.company,
            period=self.period,
            number="AS-BORRADOR",
            entry_date=date(2026, 1, 10),
            description="No debe aparecer",
        )
        JournalLine.objects.create(
            entry=draft, account=self.cash, debit=Decimal("900.00")
        )
        JournalLine.objects.create(
            entry=draft, account=self.income, credit=Decimal("900.00")
        )

        report = trial_balance(self.company, self.period)

        self.assertEqual(report["totals"]["period_debit"], Decimal("200.00"))
        self.assertEqual(report["totals"]["period_credit"], Decimal("200.00"))
        self.assertEqual(report["totals"]["balance_debit"], Decimal("150.00"))
        self.assertEqual(report["totals"]["balance_credit"], Decimal("150.00"))

    def test_financial_statements_calculate_net_result(self):
        position = financial_position(self.company, self.period)
        income_statement_report = income_statement(self.company, self.period)

        self.assertEqual(position["totals"]["assets"], Decimal("100.00"))
        self.assertEqual(position["totals"]["net_result"], Decimal("100.00"))
        self.assertEqual(
            position["totals"]["assets"],
            position["totals"]["liabilities_and_equity"],
        )
        self.assertEqual(income_statement_report["net_result"], Decimal("100.00"))

    def test_ledger_view_requires_account_from_selected_company(self):
        response = self.client.get(
            self._report_url("ledger", account=self.cash.pk)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Saldo inicial")
        self.assertContains(response, "AS-001")

        other_company = Company.objects.create(name="Empresa ajena")
        other_account = Account.objects.create(
            company=other_company,
            code="1101",
            name="Banco ajeno",
            account_type=Account.AccountType.ASSET,
        )
        response = self.client.get(
            self._report_url("ledger", account=other_account.pk)
        )
        self.assertIn("account", response.context["form"].errors)

    def test_report_cannot_use_another_company_period(self):
        other_company = Company.objects.create(name="Empresa de otro período")
        other_period = FiscalPeriod.objects.create(
            company=other_company,
            name="2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )

        response = self.client.get(
            self._report_url("trial-balance", period=other_period.pk)
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["report"])
        self.assertIn("period", response.context["form"].errors)
