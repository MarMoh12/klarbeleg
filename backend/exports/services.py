"""Export an den Steuerberater: Buchungsdatei und Originalbelege in einem ZIP."""

import csv
import hashlib
import io
import re
import zipfile
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from audit.models import AuditAction, build_entry
from exports import datev
from exports.models import Export, ExportFormat
from invoices.intake import ensure_original, workspace_dir
from invoices.models import Invoice, InvoiceStatus
from invoices.rendering import de_amount, de_date
from workspaces.models import User, Workspace


class ExportError(Exception):
    """Der Export ist so nicht möglich. Die Meldung sagt, was zu tun ist."""


def safe_name(value: str) -> str:
    return re.sub(r"[^\w.-]+", "_", value).strip("_")[:60] or "beleg"


def spreadsheet_safe(value: str) -> str:
    """Verhindert, dass Tabellenprogramme Text als Formel ausführen (CSV-Injection)."""
    return f"'{value}" if value[:1] in {"=", "+", "-", "@", "\t", "\r"} else value


def exportable(workspace: Workspace) -> list[Invoice]:
    return list(
        Invoice.objects.filter(workspace=workspace, status=InvoiceStatus.APPROVED)
        .select_related("supplier", "account", "cost_center", "document")
        .prefetch_related("lines", "approval_steps__approver")
        .order_by("invoice_date", "number")
    )


@transaction.atomic
def create_export(
    workspace: Workspace, user: User, export_format: str, *, repeat_of: Export | None = None
) -> Export:
    Workspace.objects.select_for_update().filter(pk=workspace.pk).first()
    if repeat_of is not None:
        invoices = list(repeat_of.invoices.all())
    else:
        invoices = exportable(workspace)
    if not invoices:
        raise ExportError("Es gibt keine freigegebenen Rechnungen, die noch nicht exportiert sind.")
    if export_format == ExportFormat.DATEV:
        check_datev(workspace, invoices)
    number = (Export.objects.filter(workspace=workspace).aggregate(Max("number"))["number__max"] or 0) + 1
    now = timezone.now()
    export = Export.objects.create(
        workspace=workspace,
        number=number,
        format=export_format,
        created_by=user,
        created_at=now,
        repeat_of=repeat_of,
        filename=f"Export_{number:03d}_{timezone.localdate(now):%Y-%m-%d}.zip",
    )
    export.invoices.set(invoices)
    note = f"Export {number}" + (f", Wiederholung von Export {repeat_of.number}" if repeat_of else "")
    for invoice in invoices:
        if invoice.status == InvoiceStatus.APPROVED:
            invoice.status = InvoiceStatus.EXPORTED
            invoice.save(update_fields=["status"])
        build_entry(
            invoice=invoice, action=AuditAction.EXPORTED, actor=user, created_at=now, note=note
        ).save()
    write_file(export)
    return export


def check_datev(workspace: Workspace, invoices: list[Invoice]) -> None:
    if not workspace.datev_consultant or not workspace.datev_client:
        raise ExportError(
            "Für das DATEV-Format fehlen Berater- und Mandantennummer. Die Administration trägt sie "
            "unter Einstellungen ein."
        )
    for invoice in invoices:
        if missing := datev.problems(invoice):
            raise ExportError(f"Rechnung {invoice.number}: es fehlt {', '.join(missing)}.")


def export_path(export: Export) -> Path:
    return workspace_dir(export.workspace_id) / "exports" / f"{export.pk}.zip"


def ensure_file(export: Export) -> Path:
    path = export_path(export)
    if not path.exists():
        write_file(export)
    return path


def write_file(export: Export) -> None:
    invoices = list(
        export.invoices.select_related("supplier", "account", "cost_center", "document")
        .prefetch_related("lines", "approval_steps__approver")
        .order_by("invoice_date", "number")
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        names = {}
        for invoice in invoices:
            document = getattr(invoice, "document", None)
            if document is None:
                continue
            supplier = invoice.supplier.name if invoice.supplier else "Lieferant"
            extension = Path(document.original_name).suffix
            name = f"belege/{safe_name(invoice.number)}_{safe_name(supplier)}{extension}"
            names[invoice.pk] = name
            archive.write(ensure_original(document), name)
        if export.format == ExportFormat.DATEV:
            for filename, content in datev_files(export, invoices):
                archive.writestr(filename, content)
        else:
            archive.writestr("buchungen.csv", csv_file(invoices, names))
        archive.writestr("LIESMICH.txt", readme(export, invoices))
    content = buffer.getvalue()
    path = export_path(export)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    export.sha256 = hashlib.sha256(content).hexdigest()
    export.save(update_fields=["sha256"])


CSV_COLUMNS = [
    "Rechnungsnummer",
    "Lieferant",
    "Kreditor",
    "Rechnungsdatum",
    "Leistungsdatum",
    "Fällig am",
    "Netto",
    "Umsatzsteuer",
    "Brutto",
    "Skonto in Prozent",
    "Skonto bis",
    "IBAN",
    "Konto",
    "Kostenstelle",
    "Freigegeben von",
    "Beleg",
]


def plain(value: Decimal | None) -> str:
    """Betrag ohne Tausenderpunkt, damit Tabellenprogramme ihn sicher als Zahl lesen."""
    return "" if value is None else f"{value:.2f}".replace(".", ",")


def csv_file(invoices: list[Invoice], names: dict[Any, str]) -> bytes:
    """Für Excel: Semikolon, deutsche Zahlen, UTF-8 mit Kennung."""
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for invoice in invoices:
        approvers = ", ".join(
            step.approver.full_name for step in invoice.approval_steps.all() if step.status == "approved"
        )
        cells = [
            invoice.number,
            invoice.supplier.name if invoice.supplier else "",
            invoice.supplier.creditor_number if invoice.supplier else "",
            de_date(invoice.invoice_date),
            de_date(invoice.service_date),
            de_date(invoice.due_date),
            plain(invoice.net_amount),
            plain(invoice.tax_amount),
            plain(invoice.gross_amount),
            plain(invoice.discount_percent),
            de_date(invoice.discount_until),
            invoice.iban,
            invoice.account.number if invoice.account else "",
            invoice.cost_center.number if invoice.cost_center else "",
            approvers,
            names.get(invoice.pk, ""),
        ]
        writer.writerow([spreadsheet_safe(str(cell)) for cell in cells])
    return ("﻿" + output.getvalue()).encode("utf-8")


def datev_files(export: Export, invoices: list[Invoice]) -> list[tuple[str, bytes]]:
    """Je Wirtschaftsjahr eine Datei, wie DATEV es empfiehlt."""
    workspace = export.workspace
    assert workspace.datev_consultant and workspace.datev_client  # noqa: S101
    by_year: dict[date, list[Invoice]] = defaultdict(list)
    for invoice in invoices:
        assert invoice.invoice_date is not None  # noqa: S101
        by_year[datev.fiscal_year_start(invoice.invoice_date, workspace.fiscal_year_start_month)].append(
            invoice
        )
    tax_keys = {Decimal(19): workspace.datev_tax_key_19, Decimal(7): workspace.datev_tax_key_7}
    files = []
    for start, group in sorted(by_year.items()):
        dates = [invoice.invoice_date for invoice in group if invoice.invoice_date]
        lines = [
            datev.header(
                created=timezone.localtime(export.created_at),
                consultant=workspace.datev_consultant,
                client=workspace.datev_client,
                fiscal_start=start,
                account_length=workspace.datev_account_length,
                first=min(dates),
                last=max(dates),
                title=f"Klarbeleg Export {export.number}",
                chart=workspace.datev_chart,
            ),
            ";".join(datev.COLUMNS),
            *[
                datev.row(invoice, tax_keys=tax_keys, account_length=workspace.datev_account_length)
                for invoice in group
            ],
        ]
        name = f"EXTF_Buchungsstapel_{min(dates):%Y%m%d}_{max(dates):%Y%m%d}.csv"
        files.append((name, ("\r\n".join(lines) + "\r\n").encode(datev.ENCODING, errors="replace")))
    return files


def readme(export: Export, invoices: list[Invoice]) -> str:
    total = sum((invoice.gross_amount or Decimal(0) for invoice in invoices), Decimal(0))
    lines = [
        f"Klarbeleg, Export {export.number} vom {timezone.localtime(export.created_at):%d.%m.%Y %H:%M}",
        f"{len(invoices)} Rechnungen, zusammen {de_amount(total)} EUR",
    ]
    if export.repeat_of:
        lines.append(f"Achtung: Wiederholung von Export {export.repeat_of.number}. Nicht doppelt buchen.")
    if export.format == ExportFormat.DATEV:
        lines.append(
            "DATEV-Format (Beta): Bitte prüfen Sie den ersten Import mit Ihrem Steuerberater. "
            "Die Buchungen sind nicht festgeschrieben."
        )
    lines.append("Die Belege liegen im Ordner belege, unverändert im Original.")
    lines.append("Dieser Export ersetzt keine revisionssichere Archivierung nach GoBD.")
    return "\r\n".join(lines) + "\r\n"
