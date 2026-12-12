"""Niemand darf Daten eines anderen Arbeitsbereichs lesen oder ändern."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import URLPattern, get_resolver
from rest_framework.test import APIClient

from approvals.views import ApprovalLinkPageView, ApprovalLinkView, MyApprovalsView
from demo.views import ResetDemoView, StartDemoView, SwitchUserView
from invoices.models import Invoice, Supplier
from invoices.views import OverviewView
from mails.views import ConfirmCodeView, RequestCodeView
from tests.conftest import client_for, colleague
from workspaces.access import WorkspaceScoped
from workspaces.models import Role
from workspaces.views import CompanySettingsView, LoginView, LogoutView, SessionView

# Ansichten, die den Arbeitsbereich selbst bestimmen. Jede ist hier bewusst eingetragen.
REVIEWED_VIEWS = {
    SessionView,
    LoginView,
    LogoutView,
    StartDemoView,
    ResetDemoView,
    SwitchUserView,
    OverviewView,
    # Zugang über ein zufälliges Token aus der Mail, nicht über die Anmeldung:
    ApprovalLinkView,
    ApprovalLinkPageView,
    # Filtern selbst nach der angemeldeten Person beziehungsweise ihrer Demo:
    MyApprovalsView,
    RequestCodeView,
    ConfirmCodeView,
    CompanySettingsView,
}


def api_views(patterns=None):
    for pattern in patterns or get_resolver().url_patterns:
        if isinstance(pattern, URLPattern):
            view = getattr(pattern.callback, "cls", None)
            if view is not None:
                yield view
        else:
            yield from api_views(pattern.url_patterns)


def test_every_view_is_limited_to_the_workspace():
    views = set(api_views())
    assert len(views) > len(REVIEWED_VIEWS)
    unprotected = {v for v in views if not issubclass(v, WorkspaceScoped)} - REVIEWED_VIEWS
    assert not unprotected, f"Ohne Eingrenzung auf den Arbeitsbereich: {unprotected}"


@pytest.mark.parametrize("path", ["invoices", "suppliers"])
def test_lists_contain_only_own_records(api, user, stranger, path):
    response = api.get(f"/api/{path}/")
    rows = response.data["results"] if path == "invoices" else response.data
    model = Invoice if path == "invoices" else Supplier
    own = {str(pk) for pk in model.objects.for_workspace(user.workspace).values_list("pk", flat=True)}
    assert {row["id"] for row in rows} == own


def test_foreign_invoice_is_not_found(api, stranger):
    foreign = Invoice.objects.for_workspace(stranger.workspace).first()
    assert api.get(f"/api/invoices/{foreign.pk}/").status_code == 404


def test_foreign_user_cannot_be_changed(user, stranger):
    admin = client_for(colleague(user, Role.ADMIN))
    response = admin.patch(f"/api/users/{stranger.pk}/", {"role": "admin"}, format="json")
    assert response.status_code == 404
    stranger.refresh_from_db()
    assert stranger.role == Role.ACCOUNTING


def test_workspace_cannot_be_chosen_when_creating_users(user, stranger):
    admin = client_for(colleague(user, Role.ADMIN))
    response = admin.post(
        "/api/users/",
        {
            "first_name": "Eva",
            "last_name": "Neu",
            "email": "eva@example.com",
            "role": "approver",
            "workspace": str(stranger.workspace.pk),
        },
        format="json",
    )
    assert response.status_code == 201
    assert user.workspace.users.filter(pk=response.data["id"]).exists()


def test_switching_to_a_foreign_user_is_not_possible(api, stranger):
    response = api.post("/api/demo/switch-user/", {"user_id": str(stranger.pk)}, format="json")
    assert response.status_code == 404


def test_references_to_foreign_records_cannot_be_saved(user, stranger):
    invoice = Invoice.objects.for_workspace(user.workspace).first()
    invoice.supplier = Supplier.objects.for_workspace(stranger.workspace).first()
    with pytest.raises(ValidationError):
        invoice.save()


def test_overview_counts_only_own_invoices(api, user, stranger):
    own = Invoice.objects.for_workspace(user.workspace).open().count()
    assert api.get("/api/overview/").data["open"]["count"] == own


@pytest.mark.parametrize("path", ["invoices", "suppliers", "users", "overview"])
def test_login_is_required(db, path):
    assert APIClient().get(f"/api/{path}/").status_code == 401
