from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail as django_mail
from django.utils import timezone

from approvals.models import ApprovalRule, ApprovalStep, StepStatus
from approvals.services import plan_steps
from audit.models import AuditAction
from demo.services import demo_iban
from invoices.models import Invoice, InvoiceStatus, SupplierIban
from mails.models import Mail, MailStatus
from mails.services import send
from tests.conftest import client_for, colleague
from workspaces.models import Role, User, Workspace


def person(user: User, first_name: str) -> User:
    return user.workspace.users.get(first_name=first_name)


@pytest.fixture
def review(user) -> Invoice:
    """Rechnung über 2.806,50 €, erfasst von der Buchhaltung."""
    return Invoice.objects.for_workspace(user.workspace).get(number="EW-88213")


def submit(api, invoice: Invoice) -> dict:
    response = api.post(f"/api/invoices/{invoice.pk}/submit/")
    assert response.status_code == 200, response.data
    return response.data


def set_gross(invoice: Invoice, gross: str) -> None:
    Invoice.objects.filter(pk=invoice.pk).update(gross_amount=Decimal(gross))
    invoice.refresh_from_db()


@pytest.mark.parametrize(
    ("gross", "approvers"),
    [
        ("400.00", {"Jonas"}),
        ("500.00", {"Jonas"}),
        ("500.01", {"Katrin"}),
        ("2806.50", {"Katrin"}),
        ("5000.00", {"Katrin", "Jonas"}),
    ],
)
def test_rules_by_amount(review, gross, approvers):
    set_gross(review, gross)
    assert {step.approver.first_name for step in plan_steps(review)} == approvers


def test_nobody_approves_what_they_captured(user, review):
    jonas = person(user, "Jonas")
    Invoice.objects.filter(pk=review.pk).update(captured_by=jonas, gross_amount=Decimal("100.00"))
    review.refresh_from_db()
    planned = plan_steps(review)
    assert jonas not in [step.approver for step in planned]
    assert len(planned) == 1


def test_changed_iban_needs_two_people(user, review):
    review.iban = demo_iban(4242)
    review.save()
    planned = plan_steps(review)
    assert len({step.approver.pk for step in planned}) == 2
    assert user.pk not in {step.approver.pk for step in planned}


def test_submit_creates_steps_and_mails(api, user, review, settings):
    settings.EMAIL_HOST = ""
    data = submit(api, review)
    assert [step["approver_name"] for step in data["approval_steps"]] == ["Katrin Voss"]
    mail = Mail.objects.get(invoice=review)
    assert mail.status == MailStatus.OUTBOX
    assert mail.subject == "Freigabe erbeten: Rechnung über 2.806,50 €"
    assert "Ebertswind" not in mail.subject  # kein frei eingegebener Text im Betreff
    assert mail.link.startswith(f"{settings.PUBLIC_URL}/freigabe/")
    assert "erst mit dem Knopf" in mail.body


def test_approval_completes_and_learns_iban(api, user, review):
    review.iban = demo_iban(4242)
    review.save()
    submit(api, review)
    approvers = [step.approver for step in ApprovalStep.objects.filter(invoice=review)]
    first = client_for(approvers[0]).post(
        f"/api/invoices/{review.pk}/decide/", {"decision": "approve"}, format="json"
    )
    assert first.data["status"] == "in_approval"
    second = client_for(approvers[1]).post(
        f"/api/invoices/{review.pk}/decide/", {"decision": "approve"}, format="json"
    )
    assert second.data["status"] == "approved"
    assert SupplierIban.objects.filter(supplier=review.supplier, iban=review.iban).exists()
    assert review.audit_entries.filter(action=AuditAction.APPROVED).count() == 2


def test_capturer_cannot_decide(api, user, review):
    submit(api, review)
    response = api.post(f"/api/invoices/{review.pk}/decide/", {"decision": "approve"}, format="json")
    assert response.status_code == 400
    review.refresh_from_db()
    assert review.status == InvoiceStatus.IN_APPROVAL


def test_reject_and_query_need_a_reason(api, user, review):
    submit(api, review)
    katrin = client_for(person(user, "Katrin"))
    for decision in ("reject", "query"):
        response = katrin.post(f"/api/invoices/{review.pk}/decide/", {"decision": decision}, format="json")
        assert response.status_code == 400
    response = katrin.post(
        f"/api/invoices/{review.pk}/decide/",
        {"decision": "query", "comment": "Welche Baustelle?"},
        format="json",
    )
    assert response.data["status"] == "query"
    # Die Buchhaltung klärt und gibt erneut weiter: Die Freigabe beginnt von vorn.
    data = submit(api, review)
    assert [step["status"] for step in data["approval_steps"]] == ["pending"]


def test_link_from_mail(user, review, api):
    submit(api, review)
    step = ApprovalStep.objects.get(invoice=review)
    token = step.issue_token()
    step.save()
    from rest_framework.test import APIClient

    phone = APIClient()  # nicht angemeldet, etwa am Handy
    page = phone.get(f"/api/approvals/link/{token}/")
    assert page.status_code == 200
    assert page.data["invoice"]["number"] == "EW-88213"
    assert page.data["is_open"] is True
    review.refresh_from_db()
    assert review.status == InvoiceStatus.IN_APPROVAL  # Abrufen allein entscheidet nichts
    assert phone.get(f"/api/approvals/link/{token}/pages/1/").status_code == 200

    decided = phone.post(f"/api/approvals/link/{token}/", {"decision": "approve"}, format="json")
    assert decided.data["invoice"]["status"] == "approved"
    # Danach ist der Link verbraucht.
    assert phone.get(f"/api/approvals/link/{token}/").status_code == 404


def test_invalid_and_expired_links(user, review, api):
    from rest_framework.test import APIClient

    submit(api, review)
    step = ApprovalStep.objects.get(invoice=review)
    token = step.issue_token()
    step.token_expires_at = timezone.now() - timedelta(minutes=1)
    step.save()
    assert APIClient().get(f"/api/approvals/link/{token}/").status_code == 404
    assert APIClient().get("/api/approvals/link/geraten/").status_code == 404


def test_link_of_expired_demo_is_dead(user, review, api):
    from rest_framework.test import APIClient

    submit(api, review)
    step = ApprovalStep.objects.get(invoice=review)
    token = step.issue_token()
    step.save()
    Workspace.objects.filter(pk=user.workspace_id).update(expires_at=timezone.now())
    assert APIClient().get(f"/api/approvals/link/{token}/").status_code == 404


def test_change_during_approval_starts_over(api, user, review):
    submit(api, review)
    old = ApprovalStep.objects.get(invoice=review)
    old_hash = old.token_hash
    api.patch(f"/api/invoices/{review.pk}/", {"number": "EW-88213-1"}, format="json")
    assert not ApprovalStep.objects.filter(token_hash=old_hash).exists()
    assert ApprovalStep.objects.filter(invoice=review, status=StepStatus.PENDING).count() == 1


def test_my_approvals(user, review, api):
    submit(api, review)
    katrin = client_for(person(user, "Katrin"))
    numbers = [row["number"] for row in katrin.get("/api/approvals/mine/").data]
    assert "EW-88213" in numbers
    jonas = client_for(person(user, "Jonas"))
    assert "EW-88213" not in [row["number"] for row in jonas.get("/api/approvals/mine/").data]


def test_approver_overview_shows_only_own_steps(user):
    jonas = client_for(person(user, "Jonas"))
    tasks = jonas.get("/api/overview/").data["tasks"]
    mine = set(
        Invoice.objects.filter(approval_steps__approver__first_name="Jonas", approval_steps__status="pending")
        .filter(workspace=user.workspace)
        .values_list("number", flat=True)
    )
    assert {task["number"] for task in tasks} == mine


def test_sample_data_has_steps_and_mails(user):
    in_approval = Invoice.objects.for_workspace(user.workspace).filter(status=InvoiceStatus.IN_APPROVAL)
    for invoice in in_approval:
        assert invoice.approval_steps.filter(status=StepStatus.PENDING).exists()
    assert Mail.objects.filter(workspace=user.workspace).count() >= in_approval.count()


def test_rules_are_managed_by_admins_only(user, stranger):
    admin = client_for(colleague(user, Role.ADMIN))
    accounting = client_for(user)
    assert accounting.get("/api/approval-rules/").status_code == 403
    assert len(admin.get("/api/approval-rules/").data) == 3
    foreign = admin.post(
        "/api/approval-rules/", {"min_amount": "0", "approver": str(stranger.pk)}, format="json"
    )
    assert foreign.status_code == 400
    wrong = admin.post(
        "/api/approval-rules/",
        {"min_amount": "100", "max_amount": "50", "approver": str(user.pk)},
        format="json",
    )
    assert wrong.status_code == 400
    rule = ApprovalRule.objects.filter(workspace=user.workspace).first()
    assert admin.delete(f"/api/approval-rules/{rule.pk}/").status_code == 204


class TestDemoMail:
    def test_real_mail_only_to_confirmed_address(self, api, user, review, settings):
        settings.EMAIL_HOST = "mailpit"
        response = api.post("/api/demo/email/", {"email": "Besucher@Example.com"}, format="json")
        assert response.status_code == 204
        code = django_mail.outbox[-1].body.split("Ihr Code lautet: ")[1][:6]
        wrong = api.post(
            "/api/demo/email/confirm/", {"email": "besucher@example.com", "code": "000000"}, format="json"
        )
        assert wrong.status_code == 400 or code == "000000"
        confirmed = api.post(
            "/api/demo/email/confirm/", {"email": "besucher@example.com", "code": code}, format="json"
        )
        assert confirmed.data["workspace"]["demo_email"] == "besucher@example.com"

        submit(api, review)
        mail = Mail.objects.get(invoice=review)
        assert mail.status == MailStatus.QUEUED
        assert mail.address == "besucher@example.com"
        assert mail.intended_address == "katrin.voss@haselbrueck.example"
        send(mail.pk)
        mail.refresh_from_db()
        assert mail.status == MailStatus.SENT
        assert django_mail.outbox[-1].to == ["besucher@example.com"]

    def test_three_codes_per_address_and_day(self, api, settings):
        settings.EMAIL_HOST = "mailpit"
        for _ in range(3):
            assert api.post("/api/demo/email/", {"email": "a@example.com"}, format="json").status_code == 204
        response = api.post("/api/demo/email/", {"email": "a@example.com"}, format="json")
        assert response.status_code == 400
        assert "drei Codes" in response.data["detail"]

    def test_bot_protection(self, api, settings, monkeypatch):
        settings.EMAIL_HOST = "mailpit"
        settings.TURNSTILE_SECRET_KEY = "geheim"
        monkeypatch.setattr("mails.turnstile.verify", lambda token, ip: token == "gut")
        assert api.post("/api/demo/email/", {"email": "a@example.com"}, format="json").status_code == 400
        ok = api.post("/api/demo/email/", {"email": "a@example.com", "turnstile_token": "gut"}, format="json")
        assert ok.status_code == 204

    def test_mail_limit_per_demo(self, api, user, settings):
        settings.EMAIL_HOST = "mailpit"
        settings.DEMO_MAILS_PER_WORKSPACE = 0
        Workspace.objects.filter(pk=user.workspace_id).update(demo_email="b@example.com")
        submit(api, Invoice.objects.for_workspace(user.workspace).get(number="EW-88213"))
        mail = Mail.objects.filter(workspace=user.workspace).latest("created_at")
        assert mail.status == MailStatus.OUTBOX
        assert "Grenze" in mail.error

    def test_failed_sending_is_visible(self, api, user, settings, monkeypatch):
        import smtplib

        settings.EMAIL_HOST = "mailpit"
        Workspace.objects.filter(pk=user.workspace_id).update(demo_email="b@example.com")
        submit(api, Invoice.objects.for_workspace(user.workspace).get(number="EW-88213"))
        mail = Mail.objects.filter(workspace=user.workspace).latest("created_at")

        def broken(self, *args, **kwargs):
            raise smtplib.SMTPException("nein")

        monkeypatch.setattr("django.core.mail.EmailMessage.send", broken)
        send(mail.pk)
        mail.refresh_from_db()
        assert mail.status == MailStatus.FAILED
        listed = api.get("/api/mails/").data["results"]
        assert any(row["status"] == "failed" and row["error"] for row in listed)

    def test_outbox_shows_only_own_mails(self, api, user, stranger):
        ids = {row["id"] for row in api.get("/api/mails/").data["results"]}
        assert ids == set(Mail.objects.filter(workspace=user.workspace).values_list("id", flat=True))
