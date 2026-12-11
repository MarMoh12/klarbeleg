from django.conf import settings
from django.contrib.auth import login
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from demo.services import DemoFullError, reset_demo, start_demo
from workspaces.access import IsWorkspaceMember, current_user
from workspaces.models import User
from workspaces.serializers import SessionSerializer
from workspaces.views import session_response


class DemoFull(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Gerade probieren sehr viele Besucher die Demo aus. Bitte versuchen Sie es in einer Stunde noch einmal."  # noqa: E501


class SwitchUserSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()


def login_demo_user(request: Request, user: User) -> None:
    login(request._request, user, backend="django.contrib.auth.backends.ModelBackend")
    if user.workspace.expires_at:
        remaining = user.workspace.expires_at - timezone.now()
        request._request.session.set_expiry(int(remaining.total_seconds()))


class DemoView(APIView):
    """Basis der Demo-Funktionen. Im Kundenbetrieb gibt es sie nicht."""

    def initial(self, request: Request, *args: object, **kwargs: object) -> None:
        if not settings.DEMO_MODE:
            raise NotFound
        super().initial(request, *args, **kwargs)


class StartDemoView(DemoView):
    permission_classes = [AllowAny]
    throttle_scope = "demo"

    @extend_schema(request=None, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        # Wer schon eine laufende Demo hat, arbeitet dort weiter.
        if not IsWorkspaceMember().has_permission(request, self):
            try:
                login_demo_user(request, start_demo())
            except DemoFullError as error:
                raise DemoFull from error
        return session_response(request)


class ResetDemoView(DemoView):
    throttle_scope = "demo"

    @extend_schema(request=None, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        login_demo_user(request, reset_demo(current_user(request)))
        return session_response(request)


class SwitchUserView(DemoView):
    """Zeigt die Demo aus Sicht einer anderen Person desselben Unternehmens."""

    @extend_schema(request=SwitchUserSerializer, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        serializer = SwitchUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        colleagues = current_user(request).workspace.users.filter(is_active=True)
        user = get_object_or_404(colleagues, pk=serializer.validated_data["user_id"])
        login_demo_user(request, user)
        return session_response(request)
