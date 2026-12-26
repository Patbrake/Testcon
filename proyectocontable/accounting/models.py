from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class Company(models.Model):
    name = models.CharField("nombre", max_length=200)
    tax_id = models.CharField("RIF", max_length=20, blank=True)
    is_active = models.BooleanField("activa", default=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "empresa"
        verbose_name_plural = "empresas"

    def __str__(self):
        return self.name


class Account(models.Model):
    class AccountType(models.TextChoices):
        ASSET = "asset", "Activo"
        LIABILITY = "liability", "Pasivo"
        EQUITY = "equity", "Patrimonio"
        INCOME = "income", "Ingreso"
        EXPENSE = "expense", "Egreso"

    company = models.ForeignKey(
        Company, on_delete=models.PROTECT, related_name="accounts", verbose_name="empresa"
    )
    code = models.CharField("código", max_length=30)
    name = models.CharField("nombre", max_length=200)
    account_type = models.CharField("tipo", max_length=12, choices=AccountType.choices)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="cuenta padre",
    )
    is_postable = models.BooleanField("permite movimientos", default=True)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        ordering = ["company_id", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"], name="account_code_unique_per_company"
            ),
        ]
        verbose_name = "cuenta contable"
        verbose_name_plural = "cuentas contables"

    def clean(self):
        super().clean()
        if self.parent_id and self.company_id != self.parent.company_id:
            raise ValidationError(
                {"parent": "La cuenta padre debe pertenecer a la misma empresa."}
            )

    def __str__(self):
        return f"{self.code} - {self.name}"


class FiscalPeriod(models.Model):
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="fiscal_periods",
        verbose_name="empresa",
    )
    name = models.CharField("nombre", max_length=100)
    start_date = models.DateField("fecha inicial")
    end_date = models.DateField("fecha final")
    is_closed = models.BooleanField("cerrado", default=False)

    class Meta:
        ordering = ["company_id", "start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"], name="period_name_unique_per_company"
            ),
        ]
        verbose_name = "período contable"
        verbose_name_plural = "períodos contables"

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(
                {"end_date": "La fecha final no puede ser anterior a la inicial."}
            )

    def __str__(self):
        return f"{self.company}: {self.name}"


class JournalEntry(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        POSTED = "posted", "Contabilizado"

    class Origin(models.TextChoices):
        MANUAL = "manual", "Manual"
        PURCHASES = "purchases", "Compras"
        SALES = "sales", "Ventas"
        INVENTORY = "inventory", "Inventario"
        TREASURY = "treasury", "Tesorería"
        PAYROLL = "payroll", "Nómina"

    company = models.ForeignKey(
        Company, on_delete=models.PROTECT, related_name="journal_entries", verbose_name="empresa"
    )
    period = models.ForeignKey(
        FiscalPeriod,
        on_delete=models.PROTECT,
        related_name="journal_entries",
        verbose_name="período",
    )
    number = models.CharField("número", max_length=30)
    entry_date = models.DateField("fecha")
    description = models.CharField("descripción", max_length=250)
    origin = models.CharField(
        "origen", max_length=12, choices=Origin.choices, default=Origin.MANUAL
    )
    source_reference = models.CharField(
        "referencia de origen", max_length=100, blank=True
    )
    status = models.CharField(
        "estado", max_length=8, choices=Status.choices, default=Status.DRAFT
    )
    created_at = models.DateTimeField("creado", auto_now_add=True)
    posted_at = models.DateTimeField("contabilizado el", null=True, blank=True)

    class Meta:
        ordering = ["-entry_date", "-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "number"], name="entry_number_unique_per_company"
            ),
            models.UniqueConstraint(
                fields=["company", "origin", "source_reference"],
                condition=~Q(source_reference=""),
                name="entry_source_unique_per_company",
            ),
        ]
        verbose_name = "asiento contable"
        verbose_name_plural = "asientos contables"

    def clean(self):
        super().clean()
        errors = {}
        if self.period_id and self.company_id != self.period.company_id:
            errors["period"] = "El período debe pertenecer a la misma empresa."
        if self.period_id and self.entry_date:
            if not self.period.start_date <= self.entry_date <= self.period.end_date:
                errors["entry_date"] = "La fecha debe estar dentro del período contable."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.company} - {self.number} - {self.description}"


class JournalLine(models.Model):
    entry = models.ForeignKey(
        JournalEntry,
        on_delete=models.CASCADE,
        related_name="lines",
        verbose_name="asiento",
    )
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT, related_name="journal_lines", verbose_name="cuenta"
    )
    description = models.CharField("descripción", max_length=250, blank=True)
    debit = models.DecimalField("debe", max_digits=18, decimal_places=2, default=0)
    credit = models.DecimalField("haber", max_digits=18, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(debit__gte=0),
                name="journal_line_debit_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(credit__gte=0),
                name="journal_line_credit_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(debit__gt=0, credit=0) | Q(credit__gt=0, debit=0)
                ),
                name="journal_line_exactly_one_side",
            ),
        ]
        verbose_name = "línea de asiento"
        verbose_name_plural = "líneas de asiento"

    def clean(self):
        super().clean()
        if self.entry_id and self.account_id:
            if self.entry.company_id != self.account.company_id:
                raise ValidationError(
                    {"account": "La cuenta debe pertenecer a la empresa del asiento."}
                )
            if not self.account.is_active or not self.account.is_postable:
                raise ValidationError(
                    {"account": "La cuenta debe estar activa y permitir movimientos."}
                )

    def __str__(self):
        return f"{self.account} | Debe {self.debit} | Haber {self.credit}"
