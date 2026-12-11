from typing import Any

from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from invoices.models import CLOSED, Invoice, InvoiceStatus, Supplier
from invoices.overview import build_overview
from invoices.serializers import (
    InvoiceDetailSerializer,
    InvoiceListSerializer,
    OverviewSerializer,
    SupplierSerializer,
)
from workspaces.access import WorkspaceScoped, current_user

FILTERS = ["all", "open", "overdue", "discount", "upcoming", *InvoiceStatus.values]


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("filter", str, enum=FILTERS),
            OpenApiParameter("search", str),
        ]
    )
)
class InvoiceViewSet(WorkspaceScoped, viewsets.ReadOnlyModelViewSet):
    queryset = Invoice.objects.select_related("supplier", "cost_center", "captured_by")

    def get_serializer_class(self) -> Any:
        return InvoiceListSerializer if self.action == "list" else InvoiceDetailSerializer

    def get_queryset(self) -> Any:
        invoices = super().get_queryset()
        if self.action != "list":
            return invoices.prefetch_related("lines", "audit_entries")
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


class OverviewView(APIView):
    @extend_schema(responses=OverviewSerializer)
    def get(self, request: Request) -> Response:
        overview = build_overview(current_user(request), timezone.localdate())
        return Response(OverviewSerializer(overview).data)
