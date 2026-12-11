from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from demo.services import delete_expired_demos, demo_iban, start_demo
from invoices.models import Invoice, InvoiceStatus, Supplier
from tests.conftest import colleague
from workspaces.models import Role, User, Workspace


def test_visitor_starts_demo_without_registration(db):
    client = APIClient()
    response = client.post("/api/demo/start/")
    assert response.data["user"]["role"] == Role.ACCOUNTING
    assert len(response.data["demo_users"]) == 4
    assert client.get("/api/invoices/").data["count"] == 30


def test_starting_again_continues_the_running_demo(db):
    client = APIClient()
    client.post("/api/demo/start/")
    client.post("/api/demo/start/")
    assert Workspace.objects.count() == 1


def test_sample_data_is_plausible(user):
    today = timezone.localdate()
    invoices = Invoice.objects.for_workspace(user.workspace)
    assert Supplier.objects.for_workspace(user.workspace).count() == 12
    assert invoices.overdue(today).exists()
    assert invoices.discount_at_risk(today).exists()
    assert invoices.due_soon(today).exists()
    for invoice in invoices:
        assert invoice.net_amount + invoice.tax_amount == invoice.gross_amount
        assert sum(line.net_amount for line in invoice.lines.all()) == invoice.net_amount
        assert invoice.received_at <= timezone.now()
        for entry in invoice.audit_entries.all():
            assert entry.created_at <= timezone.now()


def test_sample_data_does_not_show_unreachable_states(user):
    statuses = set(Invoice.objects.values_list("status", flat=True))
    assert InvoiceStatus.READING not in statuses


def test_demo_ibans_have_valid_checksum():
    iban = demo_iban(4711)
    digits = int(iban[4:] + "1314" + iban[2:4])
    assert digits % 97 == 1


def test_switch_user(api, user):
    ceo = colleague(user, Role.APPROVER)
    response = api.post("/api/demo/switch-user/", {"user_id": str(ceo.pk)}, format="json")
    assert response.data["user"]["id"] == str(ceo.pk)
    assert api.get("/api/session/").data["user"]["role"] == Role.APPROVER


def test_tasks_depend_on_role(api, user):
    def statuses():
        return {task["status"] for task in api.get("/api/overview/").data["tasks"]}

    assert statuses() == {"review", "query"}
    approver = colleague(user, Role.APPROVER)
    api.post("/api/demo/switch-user/", {"user_id": str(approver.pk)}, format="json")
    assert statuses() == {"in_approval"}


def test_reset_restores_data_and_keeps_person(api, user):
    admin = colleague(user, Role.ADMIN)
    api.post("/api/demo/switch-user/", {"user_id": str(admin.pk)}, format="json")
    Supplier.objects.for_workspace(user.workspace).update(name="Verändert")
    response = api.post("/api/demo/reset/")
    assert response.data["user"]["full_name"] == admin.full_name
    assert Workspace.objects.count() == 1
    assert not Supplier.objects.filter(name="Verändert").exists()


def test_expired_demo_is_locked_and_deleted(api, user, stranger):
    Workspace.objects.filter(pk=user.workspace_id).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )
    assert api.get("/api/session/").data["user"] is None
    assert api.get("/api/invoices/").status_code in {401, 403}

    assert delete_expired_demos() == 1
    assert set(User.objects.values_list("workspace", flat=True)) == {stranger.workspace_id}
    assert Invoice.objects.count() == 30


def test_customer_workspaces_never_expire(db):
    Workspace.objects.create(name="Beispiel GmbH")
    assert delete_expired_demos() == 0


def test_number_of_demos_is_limited(db, settings):
    settings.DEMO_MAX_WORKSPACES = 1
    start_demo()
    assert APIClient().post("/api/demo/start/").status_code == 503


@pytest.mark.parametrize("filter_name", ["open", "overdue", "discount", "upcoming", "review"])
def test_filters_match_overview(api, filter_name):
    listed = api.get("/api/invoices/", {"filter": filter_name}).data["count"]
    assert 0 < listed < 30
    if filter_name != "review":
        assert api.get("/api/overview/").data[filter_name]["count"] == listed


def test_search_finds_number_and_supplier(api):
    assert api.get("/api/invoices/", {"search": "ew-88213"}).data["count"] == 1
    assert api.get("/api/invoices/", {"search": "Quellmoor"}).data["count"] == 4
