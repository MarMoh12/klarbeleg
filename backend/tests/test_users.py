import pytest
from django.core.management import CommandError, call_command
from rest_framework.test import APIClient

from tests.conftest import client_for, colleague
from workspaces.models import Role, User
from workspaces.services import create_company

NEW_USER = {
    "first_name": "Eva",
    "last_name": "Neu",
    "email": "Eva.Neu@example.com",
    "role": "approver",
}
PASSWORD = "Kupferrohr-22mm"


@pytest.mark.parametrize("role", [Role.ACCOUNTING, Role.APPROVER])
def test_only_admins_manage_users(user, role):
    client = client_for(colleague(user, role))
    assert client.get("/api/users/").status_code == 403
    assert client.post("/api/users/", NEW_USER, format="json").status_code == 403
    assert client.patch(f"/api/users/{user.pk}/", {"role": "admin"}).status_code == 403


def test_last_admin_cannot_be_removed(user):
    admin = colleague(user, Role.ADMIN)
    client = client_for(admin)
    for change in ({"role": "approver"}, {"is_active": False}):
        response = client.patch(f"/api/users/{admin.pk}/", change, format="json")
        assert response.status_code == 400
    admin.refresh_from_db()
    assert admin.role == Role.ADMIN and admin.is_active


def test_admin_can_step_down_when_another_remains(user):
    admin = colleague(user, Role.ADMIN)
    client = client_for(admin)
    client.patch(f"/api/users/{user.pk}/", {"role": "admin"}, format="json")
    response = client.patch(f"/api/users/{admin.pk}/", {"role": "approver"}, format="json")
    assert response.status_code == 200


def test_deactivated_user_is_locked_out(user):
    client = client_for(user)
    user.is_active = False
    user.save()
    assert client.get("/api/invoices/").status_code == 401


@pytest.fixture
def company(db):
    return create_company(
        name="Beispiel GmbH",
        email="Chefin@example.com",
        password=PASSWORD,
        first_name="Ina",
        last_name="Beispiel",
    )


@pytest.mark.customer_mode
class TestCustomerMode:
    def test_login_and_logout(self, company):
        client = APIClient()
        credentials = {"email": "chefin@EXAMPLE.com", "password": PASSWORD}
        response = client.post("/api/session/login/", credentials, format="json")
        assert response.data["user"]["full_name"] == "Ina Beispiel"
        assert response.data["demo_users"] == []
        assert client.get("/api/invoices/").status_code == 200
        client.post("/api/session/logout/")
        assert client.get("/api/invoices/").status_code == 401

    def test_wrong_password(self, company):
        credentials = {"email": "chefin@example.com", "password": "falsch"}
        response = APIClient().post("/api/session/login/", credentials, format="json")
        assert response.status_code == 400

    def test_login_needs_csrf_token(self, company):
        client = APIClient(enforce_csrf_checks=True)
        credentials = {"email": "chefin@example.com", "password": PASSWORD}
        assert client.post("/api/session/login/", credentials).status_code == 403

    def test_new_user_needs_safe_password_and_can_log_in(self, company):
        admin = client_for(company.users.get())
        assert admin.post("/api/users/", NEW_USER, format="json").status_code == 400
        weak = {**NEW_USER, "password": "passwort"}
        assert admin.post("/api/users/", weak, format="json").status_code == 400
        good = {**NEW_USER, "password": PASSWORD}
        response = admin.post("/api/users/", good, format="json")
        assert response.status_code == 201
        assert "password" not in response.data
        credentials = {"email": "eva.neu@example.com", "password": PASSWORD}
        login = APIClient().post("/api/session/login/", credentials, format="json")
        assert login.status_code == 200

    def test_email_is_unique(self, company):
        admin = client_for(company.users.get())
        data = {**NEW_USER, "email": "CHEFIN@example.com", "password": PASSWORD}
        assert admin.post("/api/users/", data, format="json").status_code == 400

    @pytest.mark.parametrize("action", ["start", "reset", "switch-user"])
    def test_demo_functions_do_not_exist(self, company, action):
        admin = client_for(company.users.get())
        assert admin.post(f"/api/demo/{action}/").status_code == 404
        assert User.objects.count() == 1

    def test_company_is_set_up_only_once(self, company):
        with pytest.raises(CommandError):
            call_command(
                "setup_company", company="X", email="x@example.com", first_name="X", last_name="Y"
            )
