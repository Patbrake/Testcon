from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from accounting.models import JournalEntry


@transaction.atomic
def post_journal_entry(entry_id):
    entry = (
        JournalEntry.objects.select_for_update()
        .select_related("company", "period")
        .get(pk=entry_id)
    )
    if entry.status == JournalEntry.Status.POSTED:
        raise ValidationError("El asiento ya está contabilizado.")
    if entry.period.is_closed:
        raise ValidationError("No se puede contabilizar en un período cerrado.")
    if entry.period.company_id != entry.company_id:
        raise ValidationError("El período debe pertenecer a la empresa del asiento.")
    if not entry.period.start_date <= entry.entry_date <= entry.period.end_date:
        raise ValidationError("La fecha del asiento debe estar dentro del período.")

    lines = list(entry.lines.select_related("account").all())
    if len(lines) < 2:
        raise ValidationError("El asiento debe tener al menos dos líneas.")
    for line in lines:
        if line.account.company_id != entry.company_id:
            raise ValidationError("Todas las cuentas deben pertenecer a la empresa.")
        if not line.account.is_active or not line.account.is_postable:
            raise ValidationError("Todas las cuentas deben estar activas y permitir movimientos.")

    totals = entry.lines.aggregate(debit=Sum("debit"), credit=Sum("credit"))
    debit = totals["debit"] or 0
    credit = totals["credit"] or 0
    if debit <= 0 or debit != credit:
        raise ValidationError("El asiento debe estar balanceado y tener un importe mayor que cero.")

    entry.status = JournalEntry.Status.POSTED
    entry.posted_at = timezone.now()
    entry.save(update_fields=["status", "posted_at"])
    return entry
