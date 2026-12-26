from datetime import date

from django.core.management.base import BaseCommand

from accounting.models import Account, Company, FiscalPeriod


class Command(BaseCommand):
    help = "Crea una empresa de servicios y un catálogo básico de demostración."

    def handle(self, *args, **options):
        company, _ = Company.objects.get_or_create(
            name="Empresa Demo Servicios",
            defaults={"tax_id": "J-00000000-0"},
        )
        FiscalPeriod.objects.get_or_create(
            company=company,
            name="2026",
            defaults={
                "start_date": date(2026, 1, 1),
                "end_date": date(2026, 12, 31),
            },
        )
        accounts = [
            ("1101", "Banco", Account.AccountType.ASSET),
            ("1201", "Inventario", Account.AccountType.ASSET),
            ("2101", "Cuentas por pagar", Account.AccountType.LIABILITY),
            ("3101", "Capital", Account.AccountType.EQUITY),
            ("4101", "Ingresos por servicios", Account.AccountType.INCOME),
            ("5101", "Costo de ventas", Account.AccountType.EXPENSE),
            ("6101", "Gastos operativos", Account.AccountType.EXPENSE),
        ]
        for code, name, account_type in accounts:
            Account.objects.get_or_create(
                company=company,
                code=code,
                defaults={"name": name, "account_type": account_type},
            )
        self.stdout.write(self.style.SUCCESS(f"Datos de demostración listos: {company}"))
