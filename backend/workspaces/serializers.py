import uuid
from typing import Any

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from workspaces.models import User, Workspace
from workspaces.services import LastAdminError, ensure_admin_remains


class UserSerializer(serializers.ModelSerializer):
    role_label = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "full_name", "role", "role_label", "job_title"]
        read_only_fields = fields


class WorkspaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ["name", "is_demo", "expires_at", "demo_email"]
        read_only_fields = fields


class SessionSerializer(serializers.Serializer):
    demo_mode = serializers.BooleanField()
    ai_enabled = serializers.BooleanField(help_text="Ob PDFs und Fotos mit KI gelesen werden.")
    mail_enabled = serializers.BooleanField(help_text="Ob Mails wirklich verschickt werden können.")
    turnstile_site_key = serializers.CharField(allow_blank=True)
    user = UserSerializer(allow_null=True)
    workspace = WorkspaceSerializer(allow_null=True)
    demo_users = UserSerializer(
        many=True, help_text="Personen, in deren Rolle man in der Demo wechseln kann."
    )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)


class ManagedUserSerializer(serializers.ModelSerializer):
    """Benutzerverwaltung durch die Administration."""

    role_label = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(
        write_only=True,
        required=False,
        trim_whitespace=False,
        help_text="Startpasswort, nur beim Anlegen im Kundenbetrieb.",
    )

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "role",
            "role_label",
            "job_title",
            "is_active",
            "password",
        ]

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if self.instance is not None:
            if email != self.instance.email:
                raise serializers.ValidationError("Die Mailadresse lässt sich nicht ändern.")
            return email
        others = User.objects.all()
        if settings.DEMO_MODE:
            others = others.filter(workspace=self.context["request"].user.workspace)
        if others.filter(email=email).exists():
            raise serializers.ValidationError("Diese Mailadresse ist bereits vergeben.")
        return email

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if self.instance is not None and "password" in attrs:
            raise serializers.ValidationError({"password": "Nur beim Anlegen möglich."})
        if self.instance is None and not settings.DEMO_MODE and not attrs.get("password"):
            raise serializers.ValidationError({"password": "Bitte vergeben Sie ein Startpasswort."})
        return attrs

    def create(self, validated_data: dict[str, Any]) -> User:
        password = validated_data.pop("password", None)
        if settings.DEMO_MODE:
            return User.objects.create_user(username=f"demo-{uuid.uuid4()}", **validated_data)
        return User.objects.create_user(username=validated_data["email"], password=password, **validated_data)

    @transaction.atomic
    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        try:
            ensure_admin_remains(
                instance,
                role=validated_data.get("role", instance.role),
                is_active=validated_data.get("is_active", instance.is_active),
            )
        except LastAdminError as error:
            raise serializers.ValidationError(
                {"role": "Mindestens eine Person muss die Administration behalten."}
            ) from error
        return super().update(instance, validated_data)
