from dataclasses import asdict
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from audit.models import AuditEntry
from invoices import fields, rules
from invoices.checks import Level, run_checks
from invoices.editing import EDITABLE
from invoices.extraction import normalize_iban
from invoices.intake import words_for
from invoices.models import Account, CostCenter, Document, Invoice, InvoiceLine, Supplier
from invoices.textlayer import locate
from workspaces.models import Role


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
        fields = ["id", "action", "action_label", "actor_name", "note", "changes", "created_at"]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    is_generated_view = serializers.BooleanField(read_only=True)
    page_sizes = serializers.ListField(child=serializers.ListField(child=serializers.FloatField()))

    class Meta:
        model = Document
        fields = ["kind", "kind_label", "filename", "size", "sha256", "page_sizes", "is_generated_view"]
        read_only_fields = fields


class BoxSerializer(serializers.Serializer):
    page = serializers.IntegerField()
    x = serializers.FloatField()
    y = serializers.FloatField()
    width = serializers.FloatField()
    height = serializers.FloatField()


class FieldInfoSerializer(serializers.Serializer):
    name = serializers.ChoiceField(choices=fields.FIELD_NAMES)
    # Gleichnamige Attribute von Field werden beim Anlegen des Serializers ersetzt.
    label = serializers.CharField()  # type: ignore[assignment]
    required = serializers.BooleanField()  # type: ignore[assignment]
    source = serializers.ChoiceField(choices=fields.Source.choices, allow_null=True)  # type: ignore[assignment]
    status = serializers.ChoiceField(choices=fields.Certainty.choices, allow_null=True)
    box = BoxSerializer(allow_null=True, help_text="Fundstelle im Dokument, falls bekannt.")


class FindingSerializer(serializers.Serializer):
    code = serializers.CharField()
    level = serializers.ChoiceField(choices=Level.choices)
    title = serializers.CharField()
    action = serializers.CharField()
    field = serializers.CharField(allow_null=True)
    related = serializers.UUIDField(allow_null=True)


class StepSummarySerializer(serializers.Serializer):
    approver_name = serializers.CharField()
    approver_title = serializers.CharField()
    status = serializers.ChoiceField(choices=["pending", "approved", "rejected", "queried"])
    status_label = serializers.CharField()
    reason = serializers.CharField()
    comment = serializers.CharField()
    decided_at = serializers.DateTimeField(allow_null=True)


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500)


class InvoiceDetailSerializer(InvoiceListSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)
    audit_entries = AuditEntrySerializer(many=True, read_only=True)
    captured_by_name = serializers.CharField(source="captured_by.full_name", read_only=True)
    document = DocumentSerializer(read_only=True, allow_null=True, default=None)
    fields = serializers.SerializerMethodField(method_name="describe_fields")  # type: ignore[assignment]
    can_edit = serializers.SerializerMethodField()
    account_label = serializers.SerializerMethodField()
    findings = serializers.SerializerMethodField()
    approval_steps = serializers.SerializerMethodField()
    can_decide = serializers.SerializerMethodField()

    class Meta(InvoiceListSerializer.Meta):
        fields = [
            *InvoiceListSerializer.Meta.fields,
            "supplier",
            "cost_center",
            "account",
            "account_label",
            "service_date",
            "net_amount",
            "tax_amount",
            "iban",
            "captured_by_name",
            "lines",
            "audit_entries",
            "document",
            "fields",
            "can_edit",
            "findings",
            "approval_steps",
            "can_decide",
        ]
        read_only_fields = fields

    @extend_schema_field(FindingSerializer(many=True))
    def get_findings(self, invoice: Invoice) -> list[dict[str, Any]]:
        return [asdict(finding) for finding in run_checks(invoice, timezone.localdate())]

    @extend_schema_field(StepSummarySerializer(many=True))
    def get_approval_steps(self, invoice: Invoice) -> list[dict[str, Any]]:
        return [
            {
                "approver_name": step.approver.full_name,
                "approver_title": step.approver.job_title,
                "status": step.status,
                "status_label": step.get_status_display(),
                "reason": step.reason,
                "comment": step.comment,
                "decided_at": step.decided_at,
            }
            for step in invoice.approval_steps.all()
        ]

    def get_can_decide(self, invoice: Invoice) -> bool:
        user = self.context["request"].user
        return invoice.status == "in_approval" and any(
            step.approver_id == user.pk and step.status == "pending" for step in invoice.approval_steps.all()
        )

    def get_account_label(self, invoice: Invoice) -> str:
        return str(invoice.account) if invoice.account else ""

    def get_can_edit(self, invoice: Invoice) -> bool:
        user = self.context["request"].user
        return invoice.status in EDITABLE and user.role in {Role.ACCOUNTING, Role.ADMIN}

    @extend_schema_field(FieldInfoSerializer(many=True))
    def describe_fields(self, invoice: Invoice) -> list[dict[str, Any]]:
        document = getattr(invoice, "document", None)
        words = words_for(document) if document is not None else None
        result = []
        for name, label, required in fields.FIELDS:
            value = invoice.supplier.name if name == "supplier" and invoice.supplier else None
            if name != "supplier":
                value = getattr(invoice, name)
            origin = invoice.field_sources.get(name, {})
            result.append(
                {
                    "name": name,
                    "label": label,
                    "required": required,
                    "source": origin.get("source"),
                    "status": origin.get("status"),
                    "box": locate(words, value, last=name == "gross_amount") if words else None,
                }
            )
        return result


class WorkspaceRelatedField(serializers.PrimaryKeyRelatedField):
    """Lässt nur Datensätze des eigenen Arbeitsbereichs zu."""

    def get_queryset(self) -> Any:
        queryset = super().get_queryset()
        assert queryset is not None  # noqa: S101
        return queryset.filter(workspace=self.context["request"].user.workspace)


class InvoiceUpdateSerializer(serializers.ModelSerializer):
    supplier = WorkspaceRelatedField(queryset=Supplier.objects.all(), allow_null=True)
    cost_center = WorkspaceRelatedField(queryset=CostCenter.objects.all(), allow_null=True)
    account = WorkspaceRelatedField(queryset=Account.objects.all(), allow_null=True)

    class Meta:
        model = Invoice
        fields = [
            "supplier",
            "cost_center",
            "account",
            "number",
            "invoice_date",
            "service_date",
            "due_date",
            "net_amount",
            "tax_amount",
            "gross_amount",
            "discount_percent",
            "discount_until",
            "iban",
        ]
        extra_kwargs = {
            "discount_percent": {"min_value": 0, "max_value": 20},
        }

    def validate_iban(self, value: str) -> str:
        iban = normalize_iban(value)
        if iban and not iban.isalnum():
            raise serializers.ValidationError("Eine IBAN besteht nur aus Buchstaben und Ziffern.")
        return iban


class UploadSerializer(serializers.Serializer):
    files = serializers.ListField(child=serializers.FileField(), min_length=1, max_length=10)


class UploadResultSerializer(serializers.Serializer):
    filename = serializers.CharField()
    invoice = serializers.UUIDField(allow_null=True)
    error = serializers.CharField(allow_blank=True)


class SampleSerializer(serializers.Serializer):
    key = serializers.ChoiceField(choices=["einvoice", "discount", "duplicate", "fraud"])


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


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "number", "name"]
        read_only_fields = fields


class CostCenterSerializer(serializers.ModelSerializer):
    class Meta:
        model = CostCenter
        fields = ["id", "number", "name"]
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
