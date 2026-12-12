from decimal import Decimal

from rest_framework import serializers

from exports.models import Export, ExportFormat


class ExportSerializer(serializers.ModelSerializer):
    format_label = serializers.CharField(source="get_format_display", read_only=True)
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True)
    invoice_count = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    repeat_of_number = serializers.IntegerField(
        source="repeat_of.number", read_only=True, allow_null=True, default=None
    )

    class Meta:
        model = Export
        fields = [
            "id",
            "number",
            "format",
            "format_label",
            "created_at",
            "created_by_name",
            "invoice_count",
            "total",
            "repeat_of_number",
            "filename",
        ]
        read_only_fields = fields

    def get_invoice_count(self, export: Export) -> int:
        return len(export.invoices.all())

    def get_total(self, export: Export) -> Decimal:
        return sum((invoice.gross_amount or Decimal(0) for invoice in export.invoices.all()), Decimal(0))


class CreateExportSerializer(serializers.Serializer):
    format = serializers.ChoiceField(choices=ExportFormat.choices)


class ProblemSerializer(serializers.Serializer):
    invoice = serializers.UUIDField()
    number = serializers.CharField()
    missing = serializers.ListField(child=serializers.CharField())


class ReadySerializer(serializers.Serializer):
    count = serializers.IntegerField()
    total = serializers.DecimalField(max_digits=14, decimal_places=2)
    datev_ready = serializers.BooleanField()
    datev_settings_missing = serializers.BooleanField()
    problems = ProblemSerializer(many=True)
