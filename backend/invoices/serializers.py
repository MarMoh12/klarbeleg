from django.utils import timezone
from rest_framework import serializers

from audit.models import AuditEntry
from invoices import rules
from invoices.models import Invoice, InvoiceLine, Supplier


class InvoiceListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", default="", read_only=True)
    cost_center_label = serializers.SerializerMethodField()
    discount_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True, read_only=True
    )
    is_overdue = serializers.SerializerMethodField()
    is_discount_at_risk = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "number",
            "supplier_name",
            "status",
            "status_label",
            "invoice_date",
            "due_date",
            "gross_amount",
            "cost_center_label",
            "discount_percent",
            "discount_until",
            "discount_amount",
            "is_overdue",
            "is_discount_at_risk",
            "received_at",
        ]
        read_only_fields = fields

    def get_cost_center_label(self, invoice: Invoice) -> str:
        return str(invoice.cost_center) if invoice.cost_center else ""

    def get_is_overdue(self, invoice: Invoice) -> bool:
        return rules.is_overdue(
            due_date=invoice.due_date, is_open=invoice.is_open, today=timezone.localdate()
        )

    def get_is_discount_at_risk(self, invoice: Invoice) -> bool:
        return rules.is_discount_at_risk(
            discount_until=invoice.discount_until,
            percent=invoice.discount_percent,
            is_open=invoice.is_open,
            today=timezone.localdate(),
        )


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["position", "description", "quantity", "unit_price", "net_amount", "tax_rate"]
        read_only_fields = fields


class AuditEntrySerializer(serializers.ModelSerializer):
    action_label = serializers.CharField(source="get_action_display", read_only=True)

    class Meta:
        model = AuditEntry
        fields = ["id", "action", "action_label", "actor_name", "note", "created_at"]
        read_only_fields = fields


class InvoiceDetailSerializer(InvoiceListSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)
    audit_entries = AuditEntrySerializer(many=True, read_only=True)
    captured_by_name = serializers.CharField(source="captured_by.full_name", read_only=True)

    class Meta(InvoiceListSerializer.Meta):
        fields = [
            *InvoiceListSerializer.Meta.fields,
            "net_amount",
            "tax_amount",
            "iban",
            "captured_by_name",
            "lines",
            "audit_entries",
        ]
        read_only_fields = fields


class SupplierSerializer(serializers.ModelSerializer):
    ibans: serializers.RelatedField = serializers.SlugRelatedField(
        slug_field="iban", many=True, read_only=True
    )
    invoice_count = serializers.IntegerField(read_only=True)
    open_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Supplier
        fields = [
            "id",
            "name",
            "category",
            "street",
            "postal_code",
            "city",
            "vat_id",
            "ibans",
            "invoice_count",
            "open_total",
        ]
        read_only_fields = fields


class FigureSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)


class DueDaySerializer(FigureSerializer):
    date = serializers.DateField()


class OverviewSerializer(serializers.Serializer):
    today = serializers.DateField()
    open = FigureSerializer()
    overdue = FigureSerializer()
    discount = FigureSerializer()
    upcoming = FigureSerializer()
    due_days = DueDaySerializer(many=True)
    task_count = serializers.IntegerField()
    tasks = InvoiceListSerializer(many=True)
