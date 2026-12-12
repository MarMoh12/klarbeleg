from rest_framework import serializers

from approvals.models import ApprovalRule, ApprovalStep
from invoices.serializers import (
    FindingSerializer,
    InvoiceLineSerializer,
    InvoiceListSerializer,
    WorkspaceRelatedField,
)
from workspaces.models import User


class ApprovalStepSerializer(serializers.ModelSerializer):
    approver_name = serializers.CharField(source="approver.full_name", read_only=True)
    approver_title = serializers.CharField(source="approver.job_title", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ApprovalStep
        fields = [
            "id",
            "approver_name",
            "approver_title",
            "status",
            "status_label",
            "reason",
            "comment",
            "decided_at",
        ]
        read_only_fields = fields


class DecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "reject", "query"])
    comment = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class ApprovalLinkSerializer(serializers.Serializer):
    """Was der Freigeber über den Link aus der Mail sieht."""

    approver_name = serializers.CharField()
    is_open = serializers.BooleanField()
    step_status_label = serializers.CharField()
    invoice = InvoiceListSerializer()
    net_amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    tax_amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    iban = serializers.CharField()
    lines = InvoiceLineSerializer(many=True)
    findings = FindingSerializer(many=True)
    steps = ApprovalStepSerializer(many=True)
    page_count = serializers.IntegerField()
    page_sizes = serializers.ListField(child=serializers.ListField(child=serializers.FloatField()))


class ApprovalRuleSerializer(serializers.ModelSerializer):
    approver = WorkspaceRelatedField(queryset=User.objects.filter(is_active=True))
    approver_name = serializers.CharField(source="approver.full_name", read_only=True)

    class Meta:
        model = ApprovalRule
        fields = ["id", "min_amount", "max_amount", "approver", "approver_name"]

    def validate(self, attrs: dict) -> dict:
        low = attrs.get("min_amount", 0)
        high = attrs.get("max_amount")
        if low < 0:
            raise serializers.ValidationError({"min_amount": "Bitte einen Betrag ab 0 € angeben."})
        if high is not None and high < low:
            raise serializers.ValidationError(
                {"max_amount": "Der Höchstbetrag liegt unter dem Mindestbetrag."}
            )
        return attrs
