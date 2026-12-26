from decimal import Decimal

from django.db.models import Q, Sum

from accounting.models import Account, JournalEntry, JournalLine


ZERO = Decimal("0.00")


def account_activity(company, end_date, start_date=None):
    lines = JournalLine.objects.filter(
        entry__company=company,
        entry__status=JournalEntry.Status.POSTED,
        entry__entry_date__lte=end_date,
        account__company=company,
    )
    annotations = {
        "total_debit": Sum("debit"),
        "total_credit": Sum("credit"),
    }
    if start_date is not None:
        annotations.update(
            {
                "period_debit": Sum(
                    "debit", filter=Q(entry__entry_date__gte=start_date)
                ),
                "period_credit": Sum(
                    "credit", filter=Q(entry__entry_date__gte=start_date)
                ),
            }
        )
    totals = {
        row["account_id"]: row
        for row in lines.values("account_id").annotate(**annotations)
    }
    rows = []
    for account in Account.objects.filter(
        company=company, is_postable=True
    ).order_by("code"):
        amounts = totals.get(account.pk, {})
        debit = amounts.get("total_debit") or ZERO
        credit = amounts.get("total_credit") or ZERO
        row = {
            "account": account,
            "total_debit": debit,
            "total_credit": credit,
            "balance_debit": max(debit - credit, ZERO),
            "balance_credit": max(credit - debit, ZERO),
        }
        if start_date is not None:
            row["period_debit"] = amounts.get("period_debit") or ZERO
            row["period_credit"] = amounts.get("period_credit") or ZERO
        rows.append(row)
    return rows


def trial_balance(company, period):
    rows = account_activity(company, period.end_date, period.start_date)
    totals = {
        key: sum((row[key] for row in rows), ZERO)
        for key in (
            "period_debit",
            "period_credit",
            "balance_debit",
            "balance_credit",
        )
    }
    return {"rows": rows, "totals": totals}


def financial_position(company, period):
    rows = account_activity(company, period.end_date)
    assets = []
    liabilities = []
    equity = []
    net_result = ZERO
    for row in rows:
        account_type = row["account"].account_type
        if account_type == Account.AccountType.ASSET:
            row["balance"] = row["total_debit"] - row["total_credit"]
            assets.append(row)
        elif account_type == Account.AccountType.LIABILITY:
            row["balance"] = row["total_credit"] - row["total_debit"]
            liabilities.append(row)
        elif account_type == Account.AccountType.EQUITY:
            row["balance"] = row["total_credit"] - row["total_debit"]
            equity.append(row)
        elif account_type == Account.AccountType.INCOME:
            net_result += row["total_credit"] - row["total_debit"]
        elif account_type == Account.AccountType.EXPENSE:
            net_result -= row["total_debit"] - row["total_credit"]
    totals = {
        "assets": sum((row["balance"] for row in assets), ZERO),
        "liabilities": sum((row["balance"] for row in liabilities), ZERO),
        "equity": sum((row["balance"] for row in equity), ZERO),
        "net_result": net_result,
    }
    totals["liabilities_and_equity"] = (
        totals["liabilities"] + totals["equity"] + totals["net_result"]
    )
    return {
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "totals": totals,
    }


def income_statement(company, period):
    rows = account_activity(company, period.end_date, period.start_date)
    income = []
    expenses = []
    for row in rows:
        account_type = row["account"].account_type
        if account_type == Account.AccountType.INCOME:
            row["amount"] = row["period_credit"] - row["period_debit"]
            income.append(row)
        elif account_type == Account.AccountType.EXPENSE:
            row["amount"] = row["period_debit"] - row["period_credit"]
            expenses.append(row)
    income_total = sum((row["amount"] for row in income), ZERO)
    expense_total = sum((row["amount"] for row in expenses), ZERO)
    return {
        "income": income,
        "expenses": expenses,
        "income_total": income_total,
        "expense_total": expense_total,
        "net_result": income_total - expense_total,
    }


def journal_report(company, period):
    lines = (
        JournalLine.objects.filter(
            entry__company=company,
            entry__period=period,
            entry__status=JournalEntry.Status.POSTED,
            account__company=company,
        )
        .select_related("entry", "account")
        .order_by("entry__entry_date", "entry__number", "pk")
    )
    totals = lines.aggregate(debit=Sum("debit"), credit=Sum("credit"))
    return {
        "rows": lines,
        "debit_total": totals["debit"] or ZERO,
        "credit_total": totals["credit"] or ZERO,
    }


def general_ledger(company, period, account):
    base_lines = JournalLine.objects.filter(
        entry__company=company,
        entry__status=JournalEntry.Status.POSTED,
        entry__entry_date__lte=period.end_date,
        account=account,
        account__company=company,
    )
    opening = base_lines.filter(entry__entry_date__lt=period.start_date).aggregate(
        debit=Sum("debit"), credit=Sum("credit")
    )
    balance = (opening["debit"] or ZERO) - (opening["credit"] or ZERO)
    rows = [
        {
            "date": None,
            "number": "",
            "description": "Saldo inicial",
            "debit": ZERO,
            "credit": ZERO,
            "balance_debit": max(balance, ZERO),
            "balance_credit": max(-balance, ZERO),
            "is_opening": True,
        }
    ]
    period_lines = (
        base_lines.filter(entry__entry_date__gte=period.start_date)
        .select_related("entry")
        .order_by("entry__entry_date", "entry__number", "pk")
    )
    period_debit = ZERO
    period_credit = ZERO
    for line in period_lines:
        balance += line.debit - line.credit
        period_debit += line.debit
        period_credit += line.credit
        rows.append(
            {
                "date": line.entry.entry_date,
                "number": line.entry.number,
                "description": line.description or line.entry.description,
                "debit": line.debit,
                "credit": line.credit,
                "balance_debit": max(balance, ZERO),
                "balance_credit": max(-balance, ZERO),
                "is_opening": False,
            }
        )
    return {
        "rows": rows,
        "period_debit": period_debit,
        "period_credit": period_credit,
        "ending_debit": max(balance, ZERO),
        "ending_credit": max(-balance, ZERO),
    }
