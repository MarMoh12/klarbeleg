import csv
import io
import re
import zipfile
from datetime import date
from decimal import Decimal

import pytest

from audit.models import AuditAction
from exports import datev
from exports.models import Export
from exports.services import spreadsheet_safe
from invoices.models import Account, Invoice, InvoiceStatus, Supplier
from tests.conftest import client_for, colleague
from workspaces.models import Role, Workspace


def approved(user) -> list[Invoice]:
    return list(Invoice.objects.for_workspace(user.workspace).filter(status=InvoiceStatus.APPROVED))


def download(api, export_id) -> zipfile.ZipFile:
    response = api.get(f"/api/exports/{export_id}/download/")
    assert response.status_code == 200
    assert response["Content-Type"] == "application/zip"
    return zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content)))


def test_ready_shows_what_would_be_exported(api, user):
    data = api.get("/api/exports/ready/").data
    assert data["count"] == len(approved(user)) == 6
    assert data["datev_ready"] is True
    assert Decimal(data["total"]) == sum(invoice.gross_amount for invoice in approved(user))


def test_csv_export_with_documents(api, user):
    invoices = approved(user)
    response = api.post("/api/exports/", {"format": "csv"}, format="json")
    assert response.status_code == 201
    archive = download(api, response.data["id"])
    names = archive.namelist()
    assert "buchungen.csv" in names and "LIESMICH.txt" in names
    assert len([name for name in names if name.startswith("belege/")]) == len(invoices)
    content = archive.read("buchungen.csv").decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(content), delimiter=";"))
    assert rows[0][0] == "Rechnungsnummer"
    assert len(rows) == len(invoices) + 1
    assert all(re.fullmatch(r"\d+,\d{2}", row[8]) for row in rows[1:])  # Brutto mit Komma
    # Die Belege sind die unveränderten Originale.
    first = invoices[0]
    stored = next(name for name in names if name.startswith(f"belege/{first.number}"))
    assert archive.read(stored)[:5] == b"%PDF-"


def test_exported_invoices_are_locked_and_logged(api, user):
    invoices = approved(user)
    api.post("/api/exports/", {"format": "csv"}, format="json")
    for invoice in invoices:
        invoice.refresh_from_db()
        assert invoice.status == InvoiceStatus.EXPORTED
        assert invoice.audit_entries.filter(action=AuditAction.EXPORTED).exists()
    response = api.patch(f"/api/invoices/{invoices[0].pk}/", {"number": "X"}, format="json")
    assert response.status_code == 400
    # Nichts mehr da: ein zweiter Export erklärt das.
    again = api.post("/api/exports/", {"format": "csv"}, format="json")
    assert again.status_code == 400
    assert "keine freigegebenen" in again.data["detail"]


def test_repeat_is_marked(api, user):
    first = api.post("/api/exports/", {"format": "csv"}, format="json").data
    repeat = api.post(f"/api/exports/{first['id']}/repeat/").data
    assert repeat["repeat_of_number"] == first["number"]
    assert repeat["invoice_count"] == first["invoice_count"]
    readme = download(api, repeat["id"]).read("LIESMICH.txt").decode()
    assert f"Wiederholung von Export {first['number']}" in readme
    invoice = Export.objects.get(pk=repeat["id"]).invoices.first()
    assert invoice.audit_entries.filter(note__contains="Wiederholung").exists()


def test_datev_file(api, user):
    invoices = approved(user)
    response = api.post("/api/exports/", {"format": "datev"}, format="json")
    assert response.data["format_label"] == "DATEV-Format (Beta)"
    archive = download(api, response.data["id"])
    files = [name for name in archive.namelist() if name.startswith("EXTF_")]
    assert files
    lines = b"".join(archive.read(name) for name in files).decode(datev.ENCODING).split("\r\n")
    header = lines[0].split(";")
    assert header[:5] == ['"EXTF"', "700", "21", '"Buchungsstapel"', "13"]
    assert len(header) == 31
    assert header[10:12] == ["1001", "1"]
    assert header[13] == "4"
    assert lines[1].split(";")[0] == "Umsatz"
    assert len(lines[1].split(";")) == 125
    rows = [line.split(";") for line in lines if line and not line.startswith(('"EXTF"', "Umsatz"))]
    assert len(rows) == len(invoices)
    for row in rows:
        assert len(row) == 125
        assert re.fullmatch(r"(?!0{1,10},00)\d{1,10},\d{2}", row[0])
        assert row[1] == '"S"'
        assert re.fullmatch(r"\d{4}", row[6])  # Konto
        assert re.fullmatch(r"7\d{4}", row[7])  # Kreditor
        assert re.fullmatch(r"\d{4}", row[9])  # Belegdatum TTMM
        assert re.fullmatch(r'"[\w$&%*+\-/]{0,36}"', row[10])
        assert re.fullmatch(r'".{0,60}"', row[13])


def test_datev_needs_settings_and_accounts(api, user):
    Workspace.objects.filter(pk=user.workspace_id).update(datev_consultant=None)
    response = api.post("/api/exports/", {"format": "datev"}, format="json")
    assert response.status_code == 400
    assert "Mandantennummer" in response.data["detail"]
    assert api.get("/api/exports/ready/").data["datev_settings_missing"] is True

    Workspace.objects.filter(pk=user.workspace_id).update(datev_consultant=1001)
    invoice = approved(user)[0]
    Invoice.objects.filter(pk=invoice.pk).update(account=None)
    problems = api.get("/api/exports/ready/").data["problems"]
    assert problems[0]["missing"] == ["Konto"]
    assert api.post("/api/exports/", {"format": "datev"}, format="json").status_code == 400
    # CSV geht trotzdem.
    assert api.post("/api/exports/", {"format": "csv"}, format="json").status_code == 201


def test_datev_fields_are_cleaned():
    assert datev.document_number("RE 2026/17 #ä!") == "RE2026/17ä"
    assert datev.text('Firma "Klein" GmbH', 60) == '"Firma ""Klein"" GmbH"'
    assert datev.text("x" * 80, 60) == '"' + "x" * 60 + '"'
    assert datev.fiscal_year_start(date(2026, 3, 1), 7) == date(2025, 7, 1)
    assert datev.fiscal_year_start(date(2026, 8, 1), 7) == date(2026, 7, 1)


@pytest.mark.parametrize("value", ["=HYPERLINK(1)", "+1", "-1", "@SUM(A1)"])
def test_spreadsheet_formulas_are_neutralised(value):
    assert spreadsheet_safe(value).startswith("'")


def test_formula_in_supplier_name_does_not_reach_excel(api, user):
    invoice = approved(user)[0]
    Supplier.objects.filter(pk=invoice.supplier_id).update(name="=cmd|' /C calc'!A0")
    export = api.post("/api/exports/", {"format": "csv"}, format="json").data
    content = download(api, export["id"]).read("buchungen.csv").decode("utf-8-sig")
    assert ";'=cmd" in content


def test_only_accounting_exports(user):
    approver = client_for(colleague(user, Role.APPROVER))
    assert approver.get("/api/exports/").status_code == 403
    assert approver.post("/api/exports/", {"format": "csv"}, format="json").status_code == 403


def test_exports_of_other_workspaces_are_hidden(api, stranger):
    foreign = Export.objects.filter(workspace=stranger.workspace).first()
    assert api.get(f"/api/exports/{foreign.pk}/download/").status_code == 404
    assert api.post(f"/api/exports/{foreign.pk}/repeat/").status_code == 404
    ids = {row["id"] for row in api.get("/api/exports/").data}
    assert foreign.pk not in ids


def test_sample_export_can_be_downloaded(api, user):
    export = Export.objects.get(workspace=user.workspace, number=1)
    archive = download(api, export.pk)
    assert any(name.startswith("EXTF_") for name in archive.namelist())


def test_account_is_suggested_from_previous_invoice(api, user):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from demo.documents import sample_file
    from invoices.reading import read_invoice

    _, content = sample_file("einvoice", user.workspace)
    response = api.post(
        "/api/invoices/upload/", {"files": [SimpleUploadedFile("r.pdf", content)]}, format="multipart"
    )
    invoice_id = response.data[0]["invoice"]
    read_invoice(invoice_id)
    invoice = Invoice.objects.get(pk=invoice_id)
    assert invoice.account.number == "3400"
    other = Account.objects.for_workspace(user.workspace).get(number="4985")
    api.patch(f"/api/invoices/{invoice_id}/", {"account": other.pk}, format="json")
    invoice.refresh_from_db()
    assert invoice.account == other


def test_company_settings_for_admins(user):
    admin = client_for(colleague(user, Role.ADMIN))
    assert client_for(user).get("/api/company/").status_code == 403
    response = admin.patch("/api/company/", {"datev_consultant": 12345, "datev_chart": "04"}, format="json")
    assert response.status_code == 200
    assert admin.patch("/api/company/", {"datev_consultant": 5}, format="json").status_code == 400
    assert admin.patch("/api/company/", {"fiscal_year_start_month": 13}, format="json").status_code == 400
