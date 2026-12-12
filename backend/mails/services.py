"""Mails erzeugen und senden.

In der Demo gehen echte Mails nur an die bestätigte eigene Adresse des Besuchers. In Betreff und
Link steht nie frei eingegebener Text. Alles andere erscheint nur im Postausgang.
"""

import hashlib
import hmac
import logging
import secrets
import smtplib
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from approvals.models import ApprovalStep
from invoices.models import Invoice
from invoices.rendering import de_amount, de_date
from mails.models import EmailCode, Mail, MailStatus
from workspaces.models import Workspace

logger = logging.getLogger(__name__)

CODE_LIFETIME = timedelta(minutes=15)
MAX_CODE_ATTEMPTS = 5


class MailError(Exception):
    """Etwas ging nicht. Die Meldung sagt, was zu tun ist."""


def smtp_configured() -> bool:
    return bool(settings.EMAIL_HOST)


def approval_mail(step: ApprovalStep, token: str) -> Mail:
    """Bitte um Freigabe. Der Link öffnet nur die Seite, entschieden wird erst dort per Knopf."""
    invoice: Invoice = step.invoice
    amount = f"{de_amount(invoice.gross_amount)} €"
    link = f"{settings.PUBLIC_URL}/freigabe/{token}"
    lines = [
        f"Guten Tag {step.approver.first_name},",
        "",
        "bitte geben Sie diese Rechnung frei:",
        "",
        f"Lieferant: {invoice.supplier.name if invoice.supplier else 'unbekannt'}",
        f"Rechnung: {invoice.number}",
        f"Betrag: {amount}",
        f"Fällig am: {de_date(invoice.due_date)}",
    ]
    if invoice.discount_amount and invoice.discount_until:
        discount = de_amount(invoice.discount_amount)
        lines.append(f"Skonto: {discount} € bei Zahlung bis {de_date(invoice.discount_until)}")
    lines += [
        "",
        "Rechnung ansehen und entscheiden:",
        link,
        "",
        "Der Link gilt sieben Tage und nur für Sie. Freigegeben wird erst mit dem Knopf auf der Seite.",
        "",
        "Klarbeleg",
    ]
    if invoice.workspace.is_demo:
        lines += ["", "Diese Mail stammt aus einer Demo von Mohrmann IT (https://mohrmann-it.de)."]
    return Mail(
        workspace_id=invoice.workspace_id,
        invoice=invoice,
        recipient_name=step.approver.full_name,
        intended_address=step.approver.email,
        # Fester Betreff ohne frei eingegebenen Text. Der Betrag ist eine Zahl aus der Rechnung.
        subject=f"Freigabe erbeten: Rechnung über {amount}",
        body="\n".join(lines),
        link=link,
    )


def queue(mail: Mail) -> Mail:
    """Speichert die Mail und entscheidet, ob sie wirklich verschickt wird."""
    workspace: Workspace = Workspace.objects.get(pk=mail.workspace_id)
    if workspace.is_demo:
        mail.address = workspace.demo_email
        if not mail.address or not smtp_configured():
            mail.status = MailStatus.OUTBOX
        elif not within_demo_limits(workspace):
            mail.status = MailStatus.OUTBOX
            mail.error = "Grenze für echte Mails erreicht. Die Mail steht nur im Postausgang."
        else:
            mail.status = MailStatus.QUEUED
    else:
        mail.address = mail.intended_address
        mail.status = MailStatus.QUEUED if smtp_configured() and mail.address else MailStatus.OUTBOX
    mail.save()
    if mail.status == MailStatus.QUEUED:
        from mails.tasks import send_mail_task

        mail_id = mail.pk
        transaction.on_commit(lambda: send_mail_task.defer(mail_id=mail_id))
    return mail


def within_demo_limits(workspace: Workspace) -> bool:
    real = Mail.objects.exclude(status=MailStatus.OUTBOX).exclude(address="")
    today = real.filter(created_at__date=timezone.localdate()).count()
    return (
        real.filter(workspace=workspace).count() < settings.DEMO_MAILS_PER_WORKSPACE
        and today < settings.DEMO_MAILS_PER_DAY
    )


def send(mail_id: int) -> None:
    mail = Mail.objects.filter(pk=mail_id, status=MailStatus.QUEUED).first()
    if mail is None:
        return
    message = EmailMessage(subject=mail.subject, body=mail.body, to=[mail.address])
    try:
        message.send()
    except (smtplib.SMTPException, OSError) as error:
        logger.warning("Mail %s nicht gesendet: %s", mail.pk, error)
        mail.status = MailStatus.FAILED
        mail.error = "Der Mailserver hat die Mail nicht angenommen. Sie steht weiter im Postausgang."
        mail.save(update_fields=["status", "error"])
        return
    mail.status = MailStatus.SENT
    mail.sent_at = timezone.now()
    mail.save(update_fields=["status", "sent_at"])


# Bestätigung der eigenen Adresse in der Demo


def _hash(code: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{code}".encode()).hexdigest()


@transaction.atomic
def request_code(workspace: Workspace, address: str) -> None:
    address = address.strip().lower()
    if not smtp_configured():
        raise MailError("Echte Mails sind gerade nicht eingerichtet. Der Postausgang zeigt trotzdem alles.")
    today = timezone.localdate()
    sent_today = EmailCode.objects.filter(address=address, created_at__date=today).count()
    if sent_today >= settings.DEMO_CODES_PER_ADDRESS:
        raise MailError("Für diese Adresse wurden heute schon drei Codes verschickt. Bitte morgen erneut.")
    if (
        Mail.objects.exclude(status=MailStatus.OUTBOX).filter(created_at__date=today).count()
        >= settings.DEMO_MAILS_PER_DAY
    ):
        raise MailError("Heute wurden schon sehr viele Mails verschickt. Bitte versuchen Sie es morgen.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    EmailCode.objects.create(workspace=workspace, address=address, code_hash=_hash(code))
    message = EmailMessage(
        subject="Ihr Bestätigungscode für die Klarbeleg-Demo",
        body=(
            f"Ihr Code lautet: {code}\n\nEr gilt 15 Minuten. Haben Sie keinen Code angefordert, "
            "ignorieren Sie diese Mail einfach.\n\nKlarbeleg, eine Demo von Mohrmann IT"
        ),
        to=[address],
    )
    try:
        message.send()
    except (smtplib.SMTPException, OSError) as error:
        raise MailError("Der Code ließ sich nicht verschicken. Bitte prüfen Sie die Adresse.") from error


@transaction.atomic
def confirm_code(workspace: Workspace, address: str, code: str) -> None:
    address = address.strip().lower()
    entry = (
        EmailCode.objects.select_for_update()
        .filter(
            workspace=workspace, address=address, used=False, created_at__gte=timezone.now() - CODE_LIFETIME
        )
        .order_by("-created_at")
        .first()
    )
    if entry is None or entry.attempts >= MAX_CODE_ATTEMPTS:
        raise MailError("Der Code ist abgelaufen. Bitte fordern Sie einen neuen an.")
    entry.attempts += 1
    if not hmac.compare_digest(entry.code_hash, _hash(code.strip())):
        entry.save(update_fields=["attempts"])
        raise MailError("Der Code stimmt nicht. Bitte prüfen Sie ihn.")
    entry.used = True
    entry.save(update_fields=["attempts", "used"])
    workspace.demo_email = address
    workspace.save(update_fields=["demo_email"])
