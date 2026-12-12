"""Ändern und Weitergeben von Rechnungen. Jede Änderung landet im Protokoll."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from audit.models import AuditAction, build_entry
from invoices import fields
from invoices.checks import is_blocked, run_checks
from invoices.intake import ensure_original
from invoices.models import Invoice, InvoiceStatus
from workspaces.models import User

EDITABLE = {
    InvoiceStatus.REVIEW,
    InvoiceStatus.QUERY,
    InvoiceStatus.IN_APPROVAL,
    InvoiceStatus.APPROVED,
}
SUBMITTABLE = {InvoiceStatus.REVIEW, InvoiceStatus.QUERY}


class NotAllowed(Exception):
    """Die Aktion passt nicht zum Status der Rechnung. Die Meldung erklärt es."""


def _plain(value: Any) -> Any:
    """Wert für das Protokoll, lesbar und als JSON speicherbar."""
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "pk"):
        return str(value)
    return value


@transaction.atomic
def update_invoice(invoice: Invoice, user: User, values: dict[str, Any]) -> Invoice:
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    document = getattr(invoice, "document", None)
    if document is not None:
        # Der Beleg muss vor der Änderung feststehen, sonst zeigte er die neuen Werte.
        ensure_original(document)
    if invoice.status not in EDITABLE:
        raise NotAllowed(f"Im Status „{invoice.get_status_display()}“ lässt sich nichts ändern.")
    changes = {}
    for name, new in values.items():
        old = getattr(invoice, name)
        if old == new:
            continue
        changes[name] = {"old": _plain(old), "new": _plain(new)}
        setattr(invoice, name, new)
        if name in fields.FIELD_NAMES:
            invoice.field_sources[name] = {
                "source": fields.Source.HUMAN,
                "status": fields.Certainty.SURE if new not in (None, "") else fields.Certainty.MISSING,
            }
    if not changes:
        return invoice
    note = ""
    if invoice.status in {InvoiceStatus.IN_APPROVAL, InvoiceStatus.APPROVED}:
        invoice.status = InvoiceStatus.IN_APPROVAL
        note = "Die Freigabe beginnt von vorn."
    invoice.save()
    if note:
        request_approval(invoice)
    build_entry(
        invoice=invoice,
        action=AuditAction.CHANGED,
        actor=user,
        created_at=timezone.now(),
        note=note,
        changes=changes,
    ).save()
    return invoice


def missing_fields(invoice: Invoice) -> list[str]:
    values = {name: getattr(invoice, name) for name in fields.REQUIRED if name != "supplier"}
    values["supplier"] = invoice.supplier_id
    return [fields.LABELS[name] for name in fields.REQUIRED if values[name] in (None, "")]


@transaction.atomic
def submit_invoice(invoice: Invoice, user: User) -> Invoice:
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status not in SUBMITTABLE:
        raise NotAllowed("Diese Rechnung ist bereits weitergegeben oder abgeschlossen.")
    if missing := missing_fields(invoice):
        raise NotAllowed(f"Bitte ergänzen Sie: {', '.join(missing)}.")
    if is_blocked(run_checks(invoice, timezone.localdate())):
        raise NotAllowed("Die Rechnung ist gesperrt, weil sie schon einmal eingegangen ist.")
    invoice.status = InvoiceStatus.IN_APPROVAL
    invoice.save(update_fields=["status"])
    build_entry(invoice=invoice, action=AuditAction.SUBMITTED, actor=user, created_at=timezone.now()).save()
    request_approval(invoice)
    return invoice


def request_approval(invoice: Invoice) -> None:
    """Legt die Freigabeschritte an und schreibt jeder Person eine Mail."""
    from approvals.services import ApprovalError, start_approval
    from mails.services import approval_mail, queue

    try:
        steps = start_approval(invoice)
    except ApprovalError as error:
        raise NotAllowed(str(error)) from error
    for step, token in steps:
        queue(approval_mail(step, token))


REJECTABLE = {InvoiceStatus.REVIEW, InvoiceStatus.QUERY}


@transaction.atomic
def reject_invoice(invoice: Invoice, user: User, reason: str) -> Invoice:
    """Die Buchhaltung lehnt eine Rechnung ab, etwa eine Dublette. Der Grund steht im Protokoll."""
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status not in REJECTABLE:
        raise NotAllowed("Diese Rechnung lässt sich jetzt nicht ablehnen.")
    invoice.status = InvoiceStatus.REJECTED
    invoice.save(update_fields=["status"])
    build_entry(
        invoice=invoice,
        action=AuditAction.REJECTED,
        actor=user,
        created_at=timezone.now(),
        note=reason.strip(),
    ).save()
    return invoice
