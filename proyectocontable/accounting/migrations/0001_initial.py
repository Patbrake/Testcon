import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Company",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=200, verbose_name="nombre")),
                ("tax_id", models.CharField(blank=True, max_length=20, verbose_name="RIF")),
                ("is_active", models.BooleanField(default=True, verbose_name="activa")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="creada")),
            ],
            options={
                "verbose_name": "empresa",
                "verbose_name_plural": "empresas",
                "ordering": ["name"],
            },
        ),
        migrations.CreateModel(
            name="Account",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("code", models.CharField(max_length=30, verbose_name="código")),
                ("name", models.CharField(max_length=200, verbose_name="nombre")),
                (
                    "account_type",
                    models.CharField(
                        choices=[
                            ("asset", "Activo"),
                            ("liability", "Pasivo"),
                            ("equity", "Patrimonio"),
                            ("income", "Ingreso"),
                            ("expense", "Egreso"),
                        ],
                        max_length=12,
                        verbose_name="tipo",
                    ),
                ),
                (
                    "is_postable",
                    models.BooleanField(default=True, verbose_name="permite movimientos"),
                ),
                ("is_active", models.BooleanField(default=True, verbose_name="activa")),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="accounts",
                        to="accounting.company",
                        verbose_name="empresa",
                    ),
                ),
                (
                    "parent",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="children",
                        to="accounting.account",
                        verbose_name="cuenta padre",
                    ),
                ),
            ],
            options={
                "verbose_name": "cuenta contable",
                "verbose_name_plural": "cuentas contables",
                "ordering": ["company_id", "code"],
            },
        ),
        migrations.CreateModel(
            name="FiscalPeriod",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=100, verbose_name="nombre")),
                ("start_date", models.DateField(verbose_name="fecha inicial")),
                ("end_date", models.DateField(verbose_name="fecha final")),
                ("is_closed", models.BooleanField(default=False, verbose_name="cerrado")),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="fiscal_periods",
                        to="accounting.company",
                        verbose_name="empresa",
                    ),
                ),
            ],
            options={
                "verbose_name": "período contable",
                "verbose_name_plural": "períodos contables",
                "ordering": ["company_id", "start_date"],
            },
        ),
        migrations.CreateModel(
            name="JournalEntry",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("number", models.CharField(max_length=30, verbose_name="número")),
                ("entry_date", models.DateField(verbose_name="fecha")),
                ("description", models.CharField(max_length=250, verbose_name="descripción")),
                (
                    "origin",
                    models.CharField(
                        choices=[
                            ("manual", "Manual"),
                            ("purchases", "Compras"),
                            ("sales", "Ventas"),
                            ("inventory", "Inventario"),
                            ("treasury", "Tesorería"),
                            ("payroll", "Nómina"),
                        ],
                        default="manual",
                        max_length=12,
                        verbose_name="origen",
                    ),
                ),
                (
                    "source_reference",
                    models.CharField(
                        blank=True, max_length=100, verbose_name="referencia de origen"
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[("draft", "Borrador"), ("posted", "Contabilizado")],
                        default="draft",
                        max_length=8,
                        verbose_name="estado",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="creado")),
                (
                    "posted_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="contabilizado el"),
                ),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="journal_entries",
                        to="accounting.company",
                        verbose_name="empresa",
                    ),
                ),
                (
                    "period",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="journal_entries",
                        to="accounting.fiscalperiod",
                        verbose_name="período",
                    ),
                ),
            ],
            options={
                "verbose_name": "asiento contable",
                "verbose_name_plural": "asientos contables",
                "ordering": ["-entry_date", "-number"],
            },
        ),
        migrations.CreateModel(
            name="JournalLine",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("description", models.CharField(blank=True, max_length=250, verbose_name="descripción")),
                (
                    "debit",
                    models.DecimalField(
                        decimal_places=2, default=0, max_digits=18, verbose_name="debe"
                    ),
                ),
                (
                    "credit",
                    models.DecimalField(
                        decimal_places=2, default=0, max_digits=18, verbose_name="haber"
                    ),
                ),
                (
                    "account",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="journal_lines",
                        to="accounting.account",
                        verbose_name="cuenta",
                    ),
                ),
                (
                    "entry",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="lines",
                        to="accounting.journalentry",
                        verbose_name="asiento",
                    ),
                ),
            ],
            options={
                "verbose_name": "línea de asiento",
                "verbose_name_plural": "líneas de asiento",
            },
        ),
        migrations.AddConstraint(
            model_name="account",
            constraint=models.UniqueConstraint(
                fields=("company", "code"), name="account_code_unique_per_company"
            ),
        ),
        migrations.AddConstraint(
            model_name="fiscalperiod",
            constraint=models.UniqueConstraint(
                fields=("company", "name"), name="period_name_unique_per_company"
            ),
        ),
        migrations.AddConstraint(
            model_name="journalentry",
            constraint=models.UniqueConstraint(
                fields=("company", "number"), name="entry_number_unique_per_company"
            ),
        ),
        migrations.AddConstraint(
            model_name="journalentry",
            constraint=models.UniqueConstraint(
                condition=~Q(source_reference=""),
                fields=("company", "origin", "source_reference"),
                name="entry_source_unique_per_company",
            ),
        ),
        migrations.AddConstraint(
            model_name="journalline",
            constraint=models.CheckConstraint(
                condition=Q(debit__gte=0), name="journal_line_debit_nonnegative"
            ),
        ),
        migrations.AddConstraint(
            model_name="journalline",
            constraint=models.CheckConstraint(
                condition=Q(credit__gte=0), name="journal_line_credit_nonnegative"
            ),
        ),
        migrations.AddConstraint(
            model_name="journalline",
            constraint=models.CheckConstraint(
                condition=Q(debit__gt=0, credit=0) | Q(credit__gt=0, debit=0),
                name="journal_line_exactly_one_side",
            ),
        ),
    ]
