"""Legt Demo-Arbeitsbereiche an und räumt sie wieder weg."""

import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from stdnum.iso7064 import mod_11_10

from approvals.models import ApprovalRule, ApprovalStep, StepStatus
from audit.models import AuditAction, AuditEntry, build_entry
from demo import sample_data
from demo.documents import EINVOICE_SUPPLIERS
from demo.sample_data import Sample
from exports.models import Export, ExportFormat
from invoices import rules
from invoices.fields import FIELD_NAMES, Source, sources_for
from invoices.models import (
    Account,
    CostCenter,
    Document,
    DocumentKind,
    Invoice,
    InvoiceChannel,
    InvoiceLine,
    InvoiceStatus,
    Supplier,
    SupplierIban,
)
from mails.models import Mail, MailStatus
from mails.services import approval_mail
from workspaces.models import User, Workspace
from workspaces.services import delete_workspace


class DemoFullError(Exception):
    """Es laufen gerade zu viele Demos gleichzeitig."""


def demo_vat_id(number: int) -> str:
    """USt-IdNr. mit gültiger Prüfziffer. Führende Nullen vergibt das Bundeszentralamt nicht."""
    digits = f"{number:08d}"
    return f"DE{digits}{mod_11_10.calc_check_digit(digits)}"


def demo_iban(account: int) -> str:
    """Rechnerisch gültige IBAN mit einer Bankleitzahl, die es nicht gibt."""
    bban = f"00000000{account:010d}"
    checksum = 98 - int(f"{bban}131400") % 97
    return f"DE{checksum:02d}{bban}"


@transaction.atomic
def start_demo(user_key: str = sample_data.DEFAULT_USER) -> User:
    """Legt einen frischen Arbeitsbereich an und gibt die Person zurück, die angemeldet wird."""
    if Workspace.objects.filter(is_demo=True).count() >= settings.DEMO_MAX_WORKSPACES:
        raise DemoFullError
    workspace = Workspace.objects.create(
        name=sample_data.COMPANY_NAME,
        datev_consultant=sample_data.DATEV_CONSULTANT,
        datev_client=sample_data.DATEV_CLIENT,
        is_demo=True,
        expires_at=timezone.now() + timedelta(hours=settings.DEMO_LIFETIME_HOURS),
    )
    users = create_users(workspace)
    create_invoices(workspace, users)
    return users[user_key]


@transaction.atomic
def reset_demo(user: User) -> User:
    """Ersetzt den Arbeitsbereich durch einen frischen und behält möglichst die Rolle bei."""
    key = next(
        (
            key
            for key, first, last, _, _ in sample_data.USERS
            if (first, last) == (user.first_name, user.last_name)
        ),
        sample_data.DEFAULT_USER,
    )
    delete_workspace(user.workspace)
    return start_demo(key)


def delete_expired_demos() -> int:
    expired = Workspace.objects.filter(is_demo=True, expires_at__lte=timezone.now())
    count = 0
    for workspace in expired:
        delete_workspace(workspace)
        count += 1
    return count


def create_users(workspace: Workspace) -> dict[str, User]:
    users = {}
    for key, first_name, last_name, role, job_title in sample_data.USERS:
        user = User(
            workspace=workspace,
            username=f"demo-{uuid.uuid4()}",
            email=f"{first_name}.{last_name}@haselbrueck.example".lower(),
            first_name=first_name,
            last_name=last_name,
            role=role,
            job_title=job_title,
        )
        user.set_unusable_password()
        users[key] = user
    User.objects.bulk_create(users.values())
    return users


def create_invoices(workspace: Workspace, users: dict[str, User]) -> None:
    cost_centers = {
        number: CostCenter(workspace=workspace, number=number, name=name)
        for number, name in sample_data.COST_CENTERS
    }
    CostCenter.objects.bulk_create(cost_centers.values())
    accounts = {
        number: Account(workspace=workspace, number=number, name=name)
        for number, name in sample_data.ACCOUNTS
    }
    Account.objects.bulk_create(accounts.values())

    suppliers: dict[str, Supplier] = {}
    supplier_cost_centers: dict[str, CostCenter] = {}
    ibans: dict[str, SupplierIban] = {}
    for index, row in enumerate(sample_data.SUPPLIERS, start=1):
        key, name, category, street, postal_code, city, cost_center = row
        suppliers[key] = Supplier(
            workspace=workspace,
            name=name,
            category=category,
            street=street,
            postal_code=postal_code,
            city=city,
            vat_id=demo_vat_id(index),
        )
        suppliers[key].creditor_number = str(70000 + index)
        supplier_cost_centers[key] = cost_centers[cost_center]
        ibans[key] = SupplierIban(workspace=workspace, supplier=suppliers[key], iban=demo_iban(index * 1117))
    Supplier.objects.bulk_create(suppliers.values())
    SupplierIban.objects.bulk_create(ibans.values())

    invoices: list[Invoice] = []
    lines: list[InvoiceLine] = []
    entries: list[AuditEntry] = []
    for position, sample in enumerate(sample_data.INVOICES):
        received_at = receipt_time(sample, position)
        invoice = build_invoice(workspace, sample, received_at)
        invoice.supplier = suppliers[sample.supplier]
        invoice.cost_center = supplier_cost_centers[sample.supplier]
        invoice.account = accounts[sample_data.SUPPLIER_ACCOUNTS[sample.supplier]]
        invoice.iban = ibans[sample.supplier].iban
        invoice.captured_by = users["accounting"]
        invoice.channel = InvoiceChannel.SEED
        source = Source.EINVOICE if sample.supplier in EINVOICE_SUPPLIERS else Source.AI
        invoice.field_sources = sources_for({name: True for name in FIELD_NAMES}, source)
        sample_lines = build_lines(invoice, sample)
        set_amounts(invoice, sample_lines, sample.tax_rate)
        invoices.append(invoice)
        lines.extend(sample_lines)
        entries.extend(build_history(invoice, sample, users))
    Invoice.objects.bulk_create(invoices)
    InvoiceLine.objects.bulk_create(lines)
    AuditEntry.objects.bulk_create(entries)
    Document.objects.bulk_create(build_document(invoice) for invoice in invoices)
    create_approvals(workspace, users, invoices)
    create_past_export(workspace, users["accounting"], invoices)


def create_past_export(workspace: Workspace, user: User, invoices: list[Invoice]) -> None:
    """Die bereits exportierten Beispielrechnungen stammen aus einem früheren Export."""
    exported = [invoice for invoice in invoices if invoice.status == InvoiceStatus.EXPORTED]
    created = max(invoice.received_at for invoice in exported) + timedelta(days=3)
    export = Export.objects.create(
        workspace=workspace,
        number=1,
        format=ExportFormat.DATEV,
        created_by=user,
        created_at=min(created, timezone.now()),
        filename=f"Export_001_{timezone.localdate(created):%Y-%m-%d}.zip",
    )
    export.invoices.set(exported)


def rule_approvers(amount: Decimal) -> list[str]:
    """Wer laut den Beispielregeln freigibt, als Kürzel aus USERS."""
    keys: list[str] = []
    for low, high, key in sample_data.APPROVAL_RULES:
        if amount >= Decimal(low) and (high is None or amount <= Decimal(high)) and key not in keys:
            keys.append(key)
    return keys


def create_approvals(workspace: Workspace, users: dict[str, User], invoices: list[Invoice]) -> None:
    """Regeln, Freigabeschritte passend zum Status und die Mails dazu im Postausgang."""
    ApprovalRule.objects.bulk_create(
        ApprovalRule(
            workspace=workspace,
            min_amount=Decimal(low),
            max_amount=Decimal(high) if high else None,
            approver=users[key],
        )
        for low, high, key in sample_data.APPROVAL_RULES
    )
    decided = {
        InvoiceStatus.APPROVED: StepStatus.APPROVED,
        InvoiceStatus.EXPORTED: StepStatus.APPROVED,
        InvoiceStatus.REJECTED: StepStatus.REJECTED,
        InvoiceStatus.QUERY: StepStatus.QUERIED,
    }
    steps: list[ApprovalStep] = []
    mails: list[Mail] = []
    for invoice in invoices:
        if invoice.status == InvoiceStatus.IN_APPROVAL:
            for key in rule_approvers(invoice.gross_amount or Decimal(0)):
                step = ApprovalStep(
                    workspace=workspace, invoice=invoice, approver=users[key], reason="laut Freigaberegel"
                )
                token = step.issue_token()
                steps.append(step)
                mail = approval_mail(step, token)
                mail.status = MailStatus.OUTBOX
                mails.append(mail)
        elif invoice.status in decided:
            keys = rule_approvers(invoice.gross_amount or Decimal(0))
            if invoice.status == InvoiceStatus.QUERY:
                keys = ["lead"]
            elif invoice.status == InvoiceStatus.REJECTED:
                keys = ["ceo"]
            for key in keys:
                steps.append(
                    ApprovalStep(
                        workspace=workspace,
                        invoice=invoice,
                        approver=users[key],
                        status=decided[InvoiceStatus(invoice.status)],
                        reason="laut Freigaberegel",
                        decided_at=invoice.received_at + timedelta(days=1),
                    )
                )
    ApprovalStep.objects.bulk_create(steps)
    Mail.objects.bulk_create(mails)


def receipt_time(sample: Sample, position: int) -> datetime:
    """Werktäglich wirkende Uhrzeit, aber nie in der Zukunft."""
    day = timezone.localdate() - timedelta(days=sample.received_days_ago)
    moment = datetime.combine(day, time(8 + position % 3, position * 7 % 60))
    local = timezone.make_aware(moment)
    return min(local, timezone.now() - timedelta(minutes=10 + position))


def build_invoice(workspace: Workspace, sample: Sample, received_at: datetime) -> Invoice:
    invoice_date = timezone.localdate(received_at) - timedelta(days=1)
    invoice = Invoice(
        workspace=workspace,
        status=sample.status,
        number=sample.number,
        invoice_date=invoice_date,
        service_date=invoice_date - timedelta(days=2),
        due_date=invoice_date + timedelta(days=sample.payment_days),
        received_at=received_at,
    )
    if sample.discount:
        percent, days = sample.discount
        invoice.discount_percent = Decimal(percent)
        invoice.discount_until = invoice_date + timedelta(days=days)
    return invoice


def build_lines(invoice: Invoice, sample: Sample) -> list[InvoiceLine]:
    return [
        InvoiceLine(
            workspace=invoice.workspace,
            invoice=invoice,
            position=position,
            description=description,
            quantity=Decimal(quantity),
            unit_price=Decimal(unit_price),
            net_amount=rules.round_money(Decimal(quantity) * Decimal(unit_price)),
            tax_rate=sample.tax_rate,
        )
        for position, (description, quantity, unit_price) in enumerate(sample.lines, start=1)
    ]


def set_amounts(invoice: Invoice, lines: list[InvoiceLine], tax_rate: Decimal) -> None:
    net = sum((line.net_amount for line in lines), Decimal(0))
    tax = rules.round_money(net * tax_rate / 100)
    invoice.net_amount, invoice.tax_amount, invoice.gross_amount = net, tax, net + tax


def build_history(invoice: Invoice, sample: Sample, users: dict[str, User]) -> list[AuditEntry]:
    """Protokoll, das zum Status der Rechnung passt."""
    accounting, ceo = users["accounting"], users["ceo"]
    steps: list[tuple[AuditAction, User, str]] = [(AuditAction.RECEIVED, accounting, "")]
    if sample.status != InvoiceStatus.REVIEW:
        steps.append((AuditAction.SUBMITTED, accounting, ""))
    if sample.status in {InvoiceStatus.APPROVED, InvoiceStatus.EXPORTED}:
        for key in rule_approvers(invoice.gross_amount or Decimal(0)):
            steps.append((AuditAction.APPROVED, users[key], ""))
    if sample.status == InvoiceStatus.EXPORTED:
        steps.append((AuditAction.EXPORTED, accounting, ""))
    if sample.status == InvoiceStatus.QUERY:
        steps.append((AuditAction.QUERIED, users["lead"], sample.note))
    if sample.status == InvoiceStatus.REJECTED:
        steps.append((AuditAction.REJECTED, ceo, sample.note))
    return [
        build_entry(
            invoice=invoice,
            action=action,
            actor=actor,
            note=note,
            created_at=invoice.received_at + timedelta(hours=26 * number),
        )
        for number, (action, actor, note) in enumerate(steps)
    ]


def build_document(invoice: Invoice) -> Document:
    """Beleg zur Beispielrechnung. Die Datei entsteht erst beim ersten Öffnen (seed_file)."""
    return Document(
        workspace=invoice.workspace,
        invoice=invoice,
        kind=DocumentKind.PDF,
        content_type="application/pdf",
        filename=f"Rechnung_{invoice.number}.pdf",
        size=0,
        sha256="",
        original_name="original.pdf",
        display_name="original.pdf",
        page_sizes=[[595.28, 841.89]],
    )
