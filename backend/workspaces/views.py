from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from invoices import ai
from workspaces.access import IsAdmin, WorkspaceScoped, current_user
from workspaces.models import User, Workspace
from workspaces.serializers import (
    CompanySettingsSerializer,
    LoginSerializer,
    ManagedUserSerializer,
    SessionSerializer,
)


def session_response(request: Request) -> Response:
    """Beschreibt, wer gerade angemeldet ist. Die Oberfläche fragt das beim Start ab."""
    user = request._request.user
    active_user: User | None = None
    workspace: Workspace | None = None
    demo_users: list[User] = []
    if isinstance(user, User) and not user.workspace.is_expired:
        active_user, workspace = user, user.workspace
        if workspace.is_demo:
            demo_users = list(workspace.users.filter(is_active=True))
    data = {
        "demo_mode": settings.DEMO_MODE,
        "ai_enabled": ai.is_enabled(),
        "mail_enabled": bool(settings.EMAIL_HOST),
        "turnstile_site_key": settings.TURNSTILE_SITE_KEY,
        "user": active_user,
        "workspace": workspace,
        "demo_users": demo_users,
    }
    return Response(SessionSerializer(data).data)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class SessionView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=SessionSerializer)
    def get(self, request: Request) -> Response:
        return session_response(request)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    @extend_schema(request=LoginSerializer, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        if settings.DEMO_MODE:
            raise NotFound
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request._request,
            username=serializer.validated_data["email"].strip().lower(),
            password=serializer.validated_data["password"],
        )
        if user is None:
            raise ValidationError(
                {"detail": "Mailadresse oder Passwort stimmt nicht. Bitte prüfen Sie Ihre Eingabe."}
            )
        login(request._request, user)
        return session_response(request)


class LogoutView(APIView):
    @extend_schema(request=None, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        logout(request._request)
        return session_response(request)


class CompanySettingsView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=CompanySettingsSerializer)
    def get(self, request: Request) -> Response:
        return Response(CompanySettingsSerializer(current_user(request).workspace).data)

    @extend_schema(request=CompanySettingsSerializer, responses=CompanySettingsSerializer)
    def patch(self, request: Request) -> Response:
        serializer = CompanySettingsSerializer(
            current_user(request).workspace, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserViewSet(
    WorkspaceScoped,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = User.objects.all()
    serializer_class = ManagedUserSerializer
    permission_classes = [IsAdmin]
    pagination_class = None
    http_method_names = ["get", "post", "patch", "head", "options"]
