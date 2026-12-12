"""Zahlen für die Übersicht."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Count, Sum

from invoices.models import Invoice, InvoiceStatus
from workspaces.models import Role, User

TASK_LIMIT = 6

# Wer sich um welchen Status kümmert. Danach richtet sich die Aufgabenliste.
TASKS_BY_ROLE: dict[str, list[InvoiceStatus]] = {
    Role.ACCOUNTING: [InvoiceStatus.RECEIVED, InvoiceStatus.REVIEW, InvoiceStatus.QUERY],
    Role.APPROVER: [InvoiceStatus.IN_APPROVAL],
    Role.ADMIN: [
        InvoiceStatus.RECEIVED,
        InvoiceStatus.REVIEW,
        InvoiceStatus.QUERY,
        InvoiceStatus.IN_APPROVAL,
    ],
}


@dataclass
class Figure:
    count: int
    total: Decimal


@dataclass
class DueDay(Figure):
    date: date


@dataclass
class Overview:
    today: date
    open: Figure
    overdue: Figure
    discount: Figure
    upcoming: Figure
    due_days: list[DueDay]
    task_count: int
    tasks: list[Invoice]


def figure(invoices: Any) -> Figure:
    result = invoices.aggregate(count=Count("id"), total=Sum("gross_amount"))
    return Figure(count=result["count"], total=result["total"] or Decimal(0))


def build_overview(user: User, today: date) -> Overview:
    invoices = Invoice.objects.for_workspace(user.workspace)
    discounts = [i.discount_amount or Decimal(0) for i in invoices.discount_at_risk(today)]
    tasks = invoices.filter(status__in=TASKS_BY_ROLE[user.role])
    if user.role == Role.APPROVER:
        tasks = tasks.filter(approval_steps__approver=user, approval_steps__status="pending")
    tasks = tasks.order_by("due_date", "id")
    due_days = (
        invoices.due_soon(today)
        .values("due_date")
        .annotate(total=Sum("gross_amount"), count=Count("id"))
        .order_by("due_date")
    )
    return Overview(
        today=today,
        open=figure(invoices.open()),
        overdue=figure(invoices.overdue(today)),
        discount=Figure(count=len(discounts), total=sum(discounts, Decimal(0))),
        upcoming=figure(invoices.due_soon(today)),
        due_days=[
            DueDay(date=day["due_date"], total=day["total"] or Decimal(0), count=day["count"])
            for day in due_days
        ],
        task_count=tasks.count(),
        tasks=list(tasks.select_related("supplier", "cost_center")[:TASK_LIMIT]),
    )
