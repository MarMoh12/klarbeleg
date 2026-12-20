from decimal import Decimal
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from audit.models import AuditAction
from demo.documents import sample_file
from invoices.fields import Source
from invoices.intake import UploadRejected, inspect
from invoices.models import DocumentKind, Invoice, InvoiceStatus
from invoices.reading import read_invoice
from tests.conftest import client_for, colleague
from tests.test_einvoice import DATA, UBL
from workspaces.models import Role


@pytest.fixture
def run_reading(monkeypatch):
    """Liest sofort statt im Hintergrund."""
    monkeypatch.setattr("invoices.views.start_reading", lambda invoice: read_invoice(str(invoice.pk)))


def photo() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (60, 80), "white").save(buffer, "JPEG")
    return buffer.getvalue()


def upload(client, *files):
    return client.post("/api/invoices/upload/", {"files": list(files)}, format="multipart")


def test_kind_is_detected_by_content_not_name():
    assert inspect(photo()).kind == DocumentKind.IMAGE
    assert inspect(UBL).kind == DocumentKind.XML
    with pytest.raises(UploadRejected):
        inspect(b"MZ\x90\x00 ein Programm")
    with pytest.raises(UploadRejected):
        inspect(b"<html><script>alert(1)</script></html>")
    with pytest.raises(UploadRejected):
        inspect(b"%PDF-1.4 kaputt")


def test_too_large_files_are_refused(settings):
    settings.MAX_UPLOAD_BYTES = 100
    with pytest.raises(UploadRejected, match="größer"):
        inspect(photo() + b"x" * 200)


def test_zugferd_upload_is_read_without_ai(api, user, run_reading):
    _, content = sample_file("einvoice", user.workspace)
    response = upload(api, SimpleUploadedFile("rechnung.pdf", content))
    assert response.status_code == 201
    invoice = Invoice.objects.get(pk=response.data[0]["invoice"])
    assert invoice.status == InvoiceStatus.REVIEW
    assert invoice.number == "EW-88241"
    assert invoice.supplier.name == "Ebertswind Rohr und Kupfer GmbH"
    assert invoice.cost_center.number == "200"
    assert invoice.net_amount + invoice.tax_amount == invoice.gross_amount
    assert {origin["source"] for origin in invoice.field_sources.values()} == {Source.EINVOICE}
    assert {origin["status"] for origin in invoice.field_sources.values()} == {"sure"}
    assert invoice.audit_entries.filter(action=AuditAction.READ, note__contains="ohne KI").exists()

    detail = api.get(f"/api/invoices/{invoice.pk}/").data
    boxes = {field["name"]: field["box"] for field in detail["fields"]}
    assert boxes["number"] is not None and boxes["gross_amount"] is not None
    assert detail["document"]["kind"] == "pdf"


def test_original_file_stays_unchanged(api, user, run_reading):
    import hashlib

    _, content = sample_file("einvoice", user.workspace)
    invoice_id = upload(api, SimpleUploadedFile("r.pdf", content)).data[0]["invoice"]
    response = api.get(f"/api/invoices/{invoice_id}/original/")
    body = b"".join(response.streaming_content)
    assert body == content
    assert Invoice.objects.get(pk=invoice_id).document.sha256 == hashlib.sha256(content).hexdigest()
    assert response["Content-Disposition"].startswith("attachment")


def test_xrechnung_gets_a_readable_view(api, run_reading):
    invoice_id = upload(api, SimpleUploadedFile("x.xml", UBL)).data[0]["invoice"]
    detail = api.get(f"/api/invoices/{invoice_id}/").data
    assert detail["number"] == "R-2030-117"
    assert detail["document"]["is_generated_view"] is True
    page = api.get(f"/api/invoices/{invoice_id}/pages/1/")
    assert page.status_code == 200 and page["Content-Type"] == "image/webp"


def test_photo_without_ai_is_entered_by_hand(api, run_reading):
    invoice_id = upload(api, SimpleUploadedFile("foto.jpg", photo())).data[0]["invoice"]
    invoice = Invoice.objects.get(pk=invoice_id)
    assert invoice.status == InvoiceStatus.REVIEW
    assert invoice.field_sources["number"]["status"] == "missing"
    assert api.get(f"/api/invoices/{invoice_id}/pages/1/").status_code == 200


def test_bad_files_are_reported_per_file(api):
    response = upload(
        api,
        SimpleUploadedFile("gut.jpg", photo()),
        SimpleUploadedFile("boese.pdf", b"MZ ein Programm"),
    )
    errors = {row["filename"]: row["error"] for row in response.data}
    assert errors["gut.jpg"] == ""
    assert "nicht lesen" in errors["boese.pdf"]


def test_demo_upload_limit(api, settings):
    settings.DEMO_MAX_UPLOADS = 1
    assert upload(api, SimpleUploadedFile("a.jpg", photo())).status_code == 201
    response = upload(api, SimpleUploadedFile("b.jpg", photo()))
    assert response.status_code == 400
    assert "Demo zurücksetzen" in response.data["detail"]


def test_demo_upload_limit_per_ip_spans_new_demos(api, stranger, settings):
    settings.DEMO_IP_UPLOADS = 2
    assert upload(api, SimpleUploadedFile("a.jpg", photo())).status_code == 201
    other_demo = client_for(stranger)  # neue Demo, gleiche IP-Adresse
    assert upload(other_demo, SimpleUploadedFile("b.jpg", photo())).status_code == 201
    response = upload(other_demo, SimpleUploadedFile("c.jpg", photo()))
    assert response.status_code == 400
    assert "morgen" in response.data["detail"]
    other_ip = client_for(stranger)
    other_ip.defaults["REMOTE_ADDR"] = "203.0.113.7"
    assert upload(other_ip, SimpleUploadedFile("d.jpg", photo())).status_code == 201


def test_approvers_cannot_upload_or_edit(user):
    approver = client_for(colleague(user, Role.APPROVER))
    assert upload(approver, SimpleUploadedFile("a.jpg", photo())).status_code == 403
    invoice = Invoice.objects.filter(status=InvoiceStatus.REVIEW).first()
    response = approver.patch(f"/api/invoices/{invoice.pk}/", {"number": "X"}, format="json")
    assert response.status_code == 403


def test_documents_of_other_workspaces_are_not_reachable(api, stranger):
    foreign = Invoice.objects.for_workspace(stranger.workspace).first()
    assert api.get(f"/api/invoices/{foreign.pk}/original/").status_code == 404
    assert api.get(f"/api/invoices/{foreign.pk}/pages/1/").status_code == 404


def test_page_numbers_are_checked(api, user):
    invoice = Invoice.objects.for_workspace(user.workspace).first()
    assert api.get(f"/api/invoices/{invoice.pk}/pages/1/").status_code == 200
    assert api.get(f"/api/invoices/{invoice.pk}/pages/9/").status_code == 404


def test_seed_invoices_have_documents_with_findable_values(api, user):
    invoice = Invoice.objects.for_workspace(user.workspace).get(number="EW-88107")
    detail = api.get(f"/api/invoices/{invoice.pk}/").data
    boxes = {field["name"]: field["box"] for field in detail["fields"]}
    assert boxes["iban"] is not None
    assert boxes["gross_amount"]["page"] == 1
    assert DATA.gross_amount == Decimal("2806.70")
