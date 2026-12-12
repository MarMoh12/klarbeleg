from typing import Any

from django.http import FileResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from approvals.models import ApprovalRule, ApprovalStep, StepStatus
from approvals.serializers import ApprovalLinkSerializer, ApprovalRuleSerializer, DecisionSerializer
from approvals.services import ApprovalError, decide, step_by_token
from invoices.checks import run_checks
from invoices.intake import render_page
from invoices.models import Invoice
from invoices.serializers import InvoiceListSerializer
from workspaces.access import IsAdmin, WorkspaceScoped, current_user


def link_data(step: ApprovalStep) -> dict[str, Any]:
    invoice: Invoice = (
        Invoice.objects.select_related("supplier", "cost_center", "document")
        .prefetch_related("lines")
        .get(pk=step.invoice_id)
    )
    document = getattr(invoice, "document", None)
    sizes = document.page_sizes if document is not None and document.display_name else []
    return {
        "approver_name": step.approver.full_name,
        "is_open": step.status == StepStatus.PENDING,
        "step_status_label": step.get_status_display(),
        "invoice": invoice,
        "net_amount": invoice.net_amount,
        "tax_amount": invoice.tax_amount,
        "iban": invoice.iban,
        "lines": invoice.lines.all(),
        "findings": [vars(f) for f in run_checks(invoice, timezone.localdate())],
        "steps": invoice.approval_steps.select_related("approver"),
        "page_count": len(sizes),
        "page_sizes": sizes,
    }


class ApprovalLinkView(APIView):
    """Freigabe über den Link aus der Mail, ohne Anmeldung.

    Das Token ist zufällig, nur sein Prüfwert ist gespeichert. Es gilt sieben Tage und nur für
    einen Schritt einer Rechnung. Der Abruf allein entscheidet nichts, erst der POST.
    """

    permission_classes = [AllowAny]

    def get_step(self, token: str) -> ApprovalStep:
        step = step_by_token(token)
        if step is None:
            raise NotFound("Dieser Link ist abgelaufen oder wurde schon benutzt.")
        return step

    @extend_schema(responses=ApprovalLinkSerializer)
    def get(self, request: Request, token: str) -> Response:
        return Response(ApprovalLinkSerializer(link_data(self.get_step(token))).data)

    @extend_schema(request=DecisionSerializer, responses=ApprovalLinkSerializer)
    def post(self, request: Request, token: str) -> Response:
        step = self.get_step(token)
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            decide(step, serializer.validated_data["decision"], serializer.validated_data["comment"])
        except ApprovalError as error:
            raise ValidationError({"detail": str(error)}) from error
        step.refresh_from_db()
        return Response(ApprovalLinkSerializer(link_data(step)).data)


class ApprovalLinkPageView(ApprovalLinkView):
    @extend_schema(responses={(200, "image/webp"): OpenApiTypes.BINARY})
    def get(self, request: Request, token: str, number: int) -> FileResponse:  # type: ignore[override]
        step = self.get_step(token)
        document = getattr(step.invoice, "document", None)
        if document is None or not 1 <= number <= len(document.page_sizes):
            raise NotFound
        return FileResponse(open(render_page(document, number), "rb"), content_type="image/webp")


class MyApprovalsView(APIView):
    """Rechnungen, die gerade auf die Freigabe der angemeldeten Person warten."""

    @extend_schema(responses=InvoiceListSerializer(many=True))
    def get(self, request: Request) -> Response:
        user = current_user(request)
        invoices = (
            Invoice.objects.filter(
                workspace=user.workspace,
                approval_steps__approver=user,
                approval_steps__status=StepStatus.PENDING,
                status="in_approval",
            )
            .select_related("supplier", "cost_center")
            .order_by("due_date")
        )
        return Response(InvoiceListSerializer(invoices, many=True).data)


class ApprovalRuleViewSet(
    WorkspaceScoped,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = ApprovalRule.objects.select_related("approver")
    serializer_class = ApprovalRuleSerializer
    permission_classes = [IsAdmin]
    pagination_class = None
