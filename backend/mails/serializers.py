from rest_framework import serializers

from mails.models import Mail


class MailSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Mail
        fields = [
            "id",
            "recipient_name",
            "intended_address",
            "address",
            "subject",
            "body",
            "link",
            "status",
            "status_label",
            "error",
            "created_at",
            "sent_at",
            "invoice",
        ]
        read_only_fields = fields


class EmailRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=200)
    turnstile_token = serializers.CharField(required=False, allow_blank=True, default="")


class EmailConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=200)
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Der Code hat sechs Ziffern."})
