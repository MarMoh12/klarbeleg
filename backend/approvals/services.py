"""Freigabe: Schritte anlegen, entscheiden, von vorn beginnen. Alles landet im Protokoll."""

from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from approvals.models import ApprovalRule, ApprovalStep, StepStatus, hash_token
from audit.models import AuditAction, build_entry
from invoices.checks import is_blocked, needs_second_approver, run_checks
from invoices.models import Invoice, InvoiceStatus, SupplierIban
from workspaces.models import Role, User


class ApprovalError(Exception):
    """Die Entscheidung ist so nicht möglich. Die Meldung sagt, warum."""


@dataclass
class PlannedStep:
    approver: User
    reason: str


def plan_steps(invoice: Invoice) -> list[PlannedStep]:
    """Wer muss freigeben? Nach Betrag, nie wer die Rechnung erfasst hat, bei neuer IBAN zu zweit."""
    amount = invoice.gross_amount or Decimal(0)
    candidates = User.objects.filter(workspace_id=invoice.workspace_id, is_active=True)
    rules = ApprovalRule.objects.filter(workspace_id=invoice.workspace_id, approver__is_active=True)
    planned: list[PlannedStep] = []
    for rule in rules.select_related("approver"):
        if rule.applies_to(amount) and rule.approver_id not in {p.approver.pk for p in planned}:
            planned.append(PlannedStep(rule.approver, "laut Freigaberegel"))

    # Niemand gibt frei, was er selbst erfasst hat.
    if any(step.approver.pk == invoice.captured_by_id for step in planned):
        planned = [step for step in planned if step.approver.pk != invoice.captured_by_id]
        planned.extend(_substitute(candidates, invoice, planned, "statt der Person, die erfasst hat")[:1])
    if not planned:
        planned.extend(_substitute(candidates, invoice, planned, "keine Regel passt")[:1])
    if needs_second_approver(run_checks(invoice, timezone.localdate())) and len(planned) < 2:
        planned.extend(_substitute(candidates, invoice, planned, "zweite Person wegen neuer IBAN")[:1])
    return planned


def _substitute(
    candidates: object, invoice: Invoice, planned: list[PlannedStep], reason: str
) -> list[PlannedStep]:
    taken = {step.approver.pk for step in planned} | {invoice.captured_by_id}
    users = [user for user in candidates if user.pk not in taken]  # type: ignore[attr-defined]
    users.sort(key=lambda user: (user.role != Role.ADMIN, user.role != Role.APPROVER, user.last_name))
    return [PlannedStep(user, reason) for user in users]


def start_approval(invoice: Invoice) -> list[tuple[ApprovalStep, str]]:
    """Legt die Schritte an. Liefert jeden Schritt mit dem Token für den Link in der Mail."""
    ApprovalStep.objects.filter(invoice=invoice).delete()
    planned = plan_steps(invoice)
    if len(planned) < (2 if needs_second_approver(run_checks(invoice, timezone.localdate())) else 1):
        raise ApprovalError(
            "Es gibt nicht genug Personen für die Freigabe. Legen Sie unter Benutzer jemanden an."
        )
    created = []
    for plan in planned:
        step = ApprovalStep(
            workspace_id=invoice.workspace_id, invoice=invoice, approver=plan.approver, reason=plan.reason
        )
        token = step.issue_token()
        step.save()
        created.append((step, token))
    return created


def step_for(invoice: Invoice, user: User) -> ApprovalStep | None:
    return ApprovalStep.objects.filter(invoice=invoice, approver=user, status=StepStatus.PENDING).first()


def step_by_token(token: str) -> ApprovalStep | None:
    step = (
        ApprovalStep.objects.select_related("invoice", "approver", "invoice__workspace")
        .filter(token_hash=hash_token(token))
        .first()
    )
    if step is None or step.token_expires_at is None or step.token_expires_at < timezone.now():
        return None
    if step.invoice.workspace.is_expired:
        return None
    return step


@transaction.atomic
def decide(step: ApprovalStep, decision: str, comment: str = "") -> Invoice:
    step = ApprovalStep.objects.select_for_update().select_related("approver").get(pk=step.pk)
    invoice = Invoice.objects.select_for_update().get(pk=step.invoice_id)
    if step.status != StepStatus.PENDING or invoice.status != InvoiceStatus.IN_APPROVAL:
        raise ApprovalError("Über diese Rechnung wurde bereits entschieden.")
    if step.approver_id == invoice.captured_by_id:
        raise ApprovalError("Sie können keine Rechnung freigeben, die Sie selbst erfasst haben.")
    if decision in {"reject", "query"} and not comment.strip():
        raise ApprovalError("Bitte schreiben Sie kurz, warum.")
    findings = run_checks(invoice, timezone.localdate())
    if decision == "approve" and is_blocked(findings):
        raise ApprovalError("Die Rechnung ist gesperrt und kann nicht freigegeben werden.")

    now = timezone.now()
    step.status = {
        "approve": StepStatus.APPROVED,
        "reject": StepStatus.REJECTED,
        "query": StepStatus.QUERIED,
    }[decision]
    step.comment = comment.strip()[:2000]
    step.decided_at = now
    step.revoke_token()
    step.save()

    actor = step.approver
    if decision == "approve":
        open_steps = ApprovalStep.objects.filter(invoice=invoice, status=StepStatus.PENDING)
        build_entry(
            invoice=invoice, action=AuditAction.APPROVED, actor=actor, created_at=now, note=step.comment
        ).save()
        if not open_steps.exists():
            invoice.status = InvoiceStatus.APPROVED
            invoice.save(update_fields=["status"])
            learn_iban(invoice)
        return invoice

    # Ablehnen oder Rückfrage beendet alle anderen offenen Schritte.
    for other in ApprovalStep.objects.filter(invoice=invoice, status=StepStatus.PENDING):
        other.revoke_token()
        other.save(update_fields=["token_hash", "token_expires_at"])
    invoice.status = InvoiceStatus.REJECTED if decision == "reject" else InvoiceStatus.QUERY
    invoice.save(update_fields=["status"])
    action = AuditAction.REJECTED if decision == "reject" else AuditAction.QUERIED
    build_entry(invoice=invoice, action=action, actor=actor, created_at=now, note=step.comment).save()
    return invoice


def learn_iban(invoice: Invoice) -> None:
    """Nach der Freigabe ist die IBAN bekannt. Eine neue IBAN wurde dafür von zwei Personen geprüft."""
    if invoice.supplier_id and invoice.iban:
        SupplierIban.objects.get_or_create(
            workspace_id=invoice.workspace_id, supplier_id=invoice.supplier_id, iban=invoice.iban
        )
