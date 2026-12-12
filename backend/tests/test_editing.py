import pytest

from audit.models import AuditAction
from invoices.models import Invoice, InvoiceStatus, Supplier
from tests.conftest import client_for, colleague
from workspaces.models import Role


@pytest.fixture
def review(user) -> Invoice:
    return Invoice.objects.for_workspace(user.workspace).get(number="EW-88213")


def test_change_is_logged_with_old_and_new_value(api, review):
    response = api.patch(
        f"/api/invoices/{review.pk}/", {"number": "EW-88214", "gross_amount": "100.00"}, format="json"
    )
    assert response.status_code == 200
    entry = review.audit_entries.get(action=AuditAction.CHANGED)
    assert entry.changes["number"] == {"old": "EW-88213", "new": "EW-88214"}
    assert entry.changes["gross_amount"]["new"] == "100.00"
    sources = {field["name"]: field["source"] for field in response.data["fields"]}
    assert sources["number"] == "human"


def test_unchanged_values_leave_no_trace(api, review):
    api.patch(f"/api/invoices/{review.pk}/", {"number": review.number}, format="json")
    assert not review.audit_entries.filter(action=AuditAction.CHANGED).exists()


def test_supplier_of_other_workspace_is_refused(api, review, stranger):
    foreign = Supplier.objects.for_workspace(stranger.workspace).first()
    response = api.patch(f"/api/invoices/{review.pk}/", {"supplier": str(foreign.pk)}, format="json")
    assert response.status_code == 400
    review.refresh_from_db()
    assert review.supplier.workspace_id != stranger.workspace_id


def test_iban_is_normalized(api, review):
    api.patch(f"/api/invoices/{review.pk}/", {"iban": "de12 3456 7890"}, format="json")
    review.refresh_from_db()
    assert review.iban == "DE1234567890"


def test_exported_invoices_are_locked(api, user):
    exported = Invoice.objects.for_workspace(user.workspace).filter(status=InvoiceStatus.EXPORTED)[0]
    response = api.patch(f"/api/invoices/{exported.pk}/", {"number": "X"}, format="json")
    assert response.status_code == 400
    assert "Exportiert" in response.data["detail"]


def test_change_during_approval_starts_approval_again(api, user):
    approved = Invoice.objects.for_workspace(user.workspace).filter(status=InvoiceStatus.APPROVED)[0]
    api.patch(f"/api/invoices/{approved.pk}/", {"number": "NEU-1"}, format="json")
    approved.refresh_from_db()
    assert approved.status == InvoiceStatus.IN_APPROVAL
    assert "von vorn" in approved.audit_entries.get(action=AuditAction.CHANGED).note


def test_submit_needs_required_fields(api, review):
    api.patch(f"/api/invoices/{review.pk}/", {"invoice_date": None}, format="json")
    response = api.post(f"/api/invoices/{review.pk}/submit/")
    assert response.status_code == 400
    assert "Rechnungsdatum" in response.data["detail"]


def test_submit(api, review):
    response = api.post(f"/api/invoices/{review.pk}/submit/")
    assert response.data["status"] == "in_approval"
    assert review.audit_entries.filter(action=AuditAction.SUBMITTED).exists()
    assert api.post(f"/api/invoices/{review.pk}/submit/").status_code == 400


def test_approver_sees_no_edit_option(user, review):
    approver = client_for(colleague(user, Role.APPROVER))
    assert approver.get(f"/api/invoices/{review.pk}/").data["can_edit"] is False
