import hashlib
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.http import FileResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from approvals.serializers import DecisionSerializer
from invoices.editing import NotAllowed, reject_invoice, submit_invoice, update_invoice
from invoices.intake import UploadRejected, ensure_original, receive, render_page
from invoices.models import CLOSED, Account, CostCenter, Invoice, InvoiceChannel, InvoiceStatus, Supplier
from invoices.overview import build_overview
from invoices.serializers import (
    AccountSerializer,
    CostCenterSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
    InvoiceUpdateSerializer,
    OverviewSerializer,
    RejectSerializer,
    SampleSerializer,
    SupplierSerializer,
    UploadResultSerializer,
    UploadSerializer,
)
from invoices.tasks import read_invoice_task
from workspaces.access import CanCapture, IsWorkspaceMember, WorkspaceScoped, current_user

FILTERS = ["all", "open", "overdue", "discount", "upcoming", *InvoiceStatus.values]


def start_reading(invoice: Invoice) -> None:
    transaction.on_commit(lambda: read_invoice_task.defer(invoice_id=str(invoice.pk)))


def check_upload_quota(request: Request, workspace: Any, count: int) -> None:
    """In der Demo ist die Zahl der Uploads je Besucher und je IP-Adresse begrenzt."""
    if not workspace.is_demo:
        return
    used = Invoice.objects.for_workspace(workspace).exclude(channel=InvoiceChannel.SEED).count()
    if used + count > settings.DEMO_MAX_UPLOADS:
        raise ValidationError(
            {
                "detail": f"In der Demo sind bis zu {settings.DEMO_MAX_UPLOADS} Rechnungen möglich. "
                "Mit „Demo zurücksetzen“ beginnen Sie neu."
            }
        )
    # Neue Demos fangen bei null an, deshalb zählt zusätzlich die IP-Adresse, nur als Hash gespeichert.
    ip = BaseThrottle().get_ident(request)
    secret = f"{settings.SECRET_KEY}{ip}{timezone.localdate()}"
    key = "uploads-ip-" + hashlib.sha256(secret.encode()).hexdigest()
    cache.add(key, 0, timeout=24 * 60 * 60)
    if cache.get(key, 0) + count > settings.DEMO_IP_UPLOADS:
        raise ValidationError(
            {
                "detail": "Von Ihrem Anschluss kamen heute schon viele Rechnungen. "
                "Bitte versuchen Sie es morgen wieder."
            }
        )
    cache.incr(key, count)


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("filter", str, enum=FILTERS),
            OpenApiParameter("search", str),
        ]
    ),
    partial_update=extend_schema(request=InvoiceUpdateSerializer, responses=InvoiceDetailSerializer),
)
class InvoiceViewSet(
    WorkspaceScoped,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Invoice.objects.select_related("supplier", "cost_center", "account", "captured_by", "document")
    permission_classes = [CanCapture]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_throttles(self) -> Any:
        if self.action in {"upload", "sample"}:
            self.throttle_scope = "upload"
        return super().get_throttles()

    def get_serializer_class(self) -> Any:
        if self.action == "list":
            return InvoiceListSerializer
        if self.action == "partial_update":
            return InvoiceUpdateSerializer
        return InvoiceDetailSerializer

    def get_queryset(self) -> Any:
        invoices = super().get_queryset()
        if self.action != "list":
            return invoices.prefetch_related("lines", "audit_entries", "approval_steps__approver")
        today = timezone.localdate()
        selected = self.request.query_params.get("filter", "all")
        if selected == "open":
            invoices = invoices.open()
        elif selected == "overdue":
            invoices = invoices.overdue(today)
        elif selected == "discount":
            invoices = invoices.discount_at_risk(today)
        elif selected == "upcoming":
            invoices = invoices.due_soon(today)
        elif selected in InvoiceStatus.values:
            invoices = invoices.filter(status=selected)
        if text := self.request.query_params.get("search", "").strip():
            invoices = invoices.search(text[:100])
        return invoices

    def detail_response(self, invoice: Invoice) -> Response:
        invoice = self.get_queryset().get(pk=invoice.pk)
        return Response(InvoiceDetailSerializer(invoice, context=self.get_serializer_context()).data)

    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        invoice = self.get_object()
        serializer = InvoiceUpdateSerializer(
            invoice, data=request.data, partial=True, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        try:
            update_invoice(invoice, current_user(request), serializer.validated_data)
        except NotAllowed as error:
            raise ValidationError({"detail": str(error)}) from error
        return self.detail_response(invoice)

    @extend_schema(request=None, responses=InvoiceDetailSerializer)
    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str) -> Response:
        invoice = self.get_object()
        try:
            submit_invoice(invoice, current_user(request))
        except NotAllowed as error:
            raise ValidationError({"detail": str(error)}) from error
        return self.detail_response(invoice)

    @extend_schema(request=DecisionSerializer, responses=InvoiceDetailSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsWorkspaceMember])
    def decide(self, request: Request, pk: str) -> Response:
        """Entscheidung der angemeldeten Person über ihren offenen Freigabeschritt."""
        from approvals.services import ApprovalError, decide, step_for

        invoice = self.get_object()
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        step = step_for(invoice, current_user(request))
        if step is None:
            raise ValidationError({"detail": "Für Sie steht bei dieser Rechnung keine Freigabe an."})
        try:
            decide(step, serializer.validated_data["decision"], serializer.validated_data["comment"])
        except ApprovalError as error:
            raise ValidationError({"detail": str(error)}) from error
        return self.detail_response(invoice)

    @extend_schema(request=RejectSerializer, responses=InvoiceDetailSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request: Request, pk: str) -> Response:
        invoice = self.get_object()
        serializer = RejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reject_invoice(invoice, current_user(request), serializer.validated_data["reason"])
        except NotAllowed as error:
            raise ValidationError({"detail": str(error)}) from error
        return self.detail_response(invoice)

    @extend_schema(
        request={"multipart/form-data": UploadSerializer},
        responses={201: UploadResultSerializer(many=True)},
    )
    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser])
    def upload(self, request: Request) -> Response:
        serializer = UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        files = serializer.validated_data["files"]
        check_upload_quota(request, self.workspace, len(files))
        results = []
        for file in files:
            try:
                if file.size > settings.MAX_UPLOAD_BYTES:
                    raise UploadRejected(
                        f"Die Datei ist größer als {settings.MAX_UPLOAD_BYTES // 1_000_000} MB."
                    )
                invoice = receive(
                    workspace=self.workspace,
                    user=current_user(request),
                    filename=file.name,
                    content=file.read(),
                )
            except UploadRejected as error:
                results.append({"filename": file.name, "invoice": None, "error": str(error)})
                continue
            start_reading(invoice)
            results.append({"filename": file.name, "invoice": invoice.pk, "error": ""})
        return Response(UploadResultSerializer(results, many=True).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=SampleSerializer, responses={201: InvoiceDetailSerializer})
    @action(detail=False, methods=["post"])
    def sample(self, request: Request) -> Response:
        """Legt in der Demo eine vorbereitete Beispielrechnung an, als wäre sie hochgeladen."""
        from demo.documents import sample_file

        if not self.workspace.is_demo:
            raise NotFound
        serializer = SampleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        check_upload_quota(request, self.workspace, 1)
        filename, content = sample_file(serializer.validated_data["key"], self.workspace)
        invoice = receive(
            workspace=self.workspace,
            user=current_user(request),
            filename=filename,
            content=content,
            channel=InvoiceChannel.SAMPLE,
        )
        start_reading(invoice)
        response = self.detail_response(invoice)
        response.status_code = status.HTTP_201_CREATED
        return response

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"])
    def original(self, request: Request, pk: str) -> FileResponse:
        """Die unveränderte Originaldatei, nur zum Herunterladen."""
        document = getattr(self.get_object(), "document", None)
        if document is None:
            raise NotFound
        return FileResponse(
            open(ensure_original(document), "rb"),
            as_attachment=True,
            filename=document.filename,
            content_type=document.content_type,
        )

    @extend_schema(responses={(200, "image/webp"): OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"], url_path=r"pages/(?P<number>\d+)")
    def page(self, request: Request, pk: str, number: str) -> FileResponse:
        document = getattr(self.get_object(), "document", None)
        page = int(number)
        if document is None or not document.display_name:
            raise NotFound
        if not 1 <= page <= max(len(document.page_sizes), 1):
            raise NotFound
        response = FileResponse(open(render_page(document, page), "rb"), content_type="image/webp")
        response["Cache-Control"] = "private, max-age=3600"
        return response


class SupplierViewSet(WorkspaceScoped, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = (
        Supplier.objects.prefetch_related("ibans")
        .annotate(
            invoice_count=Count("invoices"),
            open_total=Coalesce(
                Sum("invoices__gross_amount", filter=~Q(invoices__status__in=CLOSED)),
                Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            ),
        )
        .order_by("name")
    )
    serializer_class = SupplierSerializer
    pagination_class = None


class AccountViewSet(WorkspaceScoped, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Account.objects.all()
    serializer_class = AccountSerializer
    pagination_class = None


class CostCenterViewSet(WorkspaceScoped, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = CostCenter.objects.all()
    serializer_class = CostCenterSerializer
    pagination_class = None


class OverviewView(APIView):
    @extend_schema(responses=OverviewSerializer)
    def get(self, request: Request) -> Response:
        overview = build_overview(current_user(request), timezone.localdate())
        return Response(OverviewSerializer(overview).data)
