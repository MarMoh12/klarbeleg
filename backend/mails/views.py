from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from demo.views import DemoView
from mails import turnstile
from mails.models import Mail
from mails.serializers import EmailConfirmSerializer, EmailRequestSerializer, MailSerializer
from mails.services import MailError, confirm_code, request_code
from workspaces.access import WorkspaceScoped, current_user
from workspaces.serializers import SessionSerializer
from workspaces.views import session_response


class MailViewSet(WorkspaceScoped, mixins.ListModelMixin, viewsets.GenericViewSet):
    """Der Postausgang: alle Mails dieses Unternehmens."""

    queryset = Mail.objects.all()
    serializer_class = MailSerializer


class RequestCodeView(DemoView):
    throttle_scope = "email"

    @extend_schema(request=EmailRequestSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        serializer = EmailRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not turnstile.verify(
            serializer.validated_data["turnstile_token"], request.META.get("REMOTE_ADDR")
        ):
            raise ValidationError(
                {
                    "detail": "Die Prüfung gegen automatische Anfragen ist fehlgeschlagen. "
                    "Bitte versuchen Sie es erneut."
                }
            )
        try:
            request_code(current_user(request).workspace, serializer.validated_data["email"])
        except MailError as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(status=204)


class ConfirmCodeView(DemoView):
    throttle_scope = "email"

    @extend_schema(request=EmailConfirmSerializer, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        serializer = EmailConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            confirm_code(
                current_user(request).workspace,
                serializer.validated_data["email"],
                serializer.validated_data["code"],
            )
        except MailError as error:
            raise ValidationError({"detail": str(error)}) from error
        return session_response(request)
