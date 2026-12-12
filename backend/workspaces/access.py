"""Zugriffsschutz. Die Eingrenzung auf den Arbeitsbereich passiert ausschließlich hier."""

from typing import Any, cast

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request

from workspaces.models import Role, User, Workspace


class CsrfSessionAuthentication(SessionAuthentication):
    """Prüft das CSRF-Token auch bei Anfragen ohne Anmeldung, etwa beim Login selbst."""

    def authenticate(self, request: Request) -> tuple[Any, None] | None:
        self.enforce_csrf(request)
        user = getattr(request._request, "user", None)
        if user is None or not user.is_active:
            return None
        return user, None

    def authenticate_header(self, request: Request) -> str:
        # Mit diesem Wert antwortet die API bei fehlender Anmeldung mit 401 statt 403.
        return "Session"


class IsWorkspaceMember(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        user = request.user
        return isinstance(user, User) and not user.workspace.is_expired


class IsAdmin(IsWorkspaceMember):
    message = "Dafür brauchen Sie die Rolle Administration."

    def has_permission(self, request: Request, view: Any) -> bool:
        return super().has_permission(request, view) and current_user(request).role == Role.ADMIN


class CanCapture(IsWorkspaceMember):
    """Alle im Unternehmen dürfen lesen. Erfassen und ändern dürfen Buchhaltung und Administration."""

    message = "Dafür brauchen Sie die Rolle Buchhaltung."

    def has_permission(self, request: Request, view: Any) -> bool:
        if not super().has_permission(request, view):
            return False
        return request.method in SAFE_METHODS or current_user(request).role in {
            Role.ACCOUNTING,
            Role.ADMIN,
        }


class CanExport(IsWorkspaceMember):
    message = "Exportieren darf die Buchhaltung."

    def has_permission(self, request: Request, view: Any) -> bool:
        return super().has_permission(request, view) and current_user(request).role in {
            Role.ACCOUNTING,
            Role.ADMIN,
        }


def current_user(request: Request) -> User:
    return cast(User, request.user)


class WorkspaceScoped:
    """Für alle Ansichten mit fachlichen Daten: liest und schreibt nur im eigenen Bereich."""

    @property
    def workspace(self) -> Workspace:
        return current_user(self.request).workspace  # type: ignore[attr-defined]

    def get_queryset(self) -> Any:
        queryset = super().get_queryset()  # type: ignore[misc]
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        return queryset.filter(workspace=self.workspace)

    def perform_create(self, serializer: Any) -> None:
        serializer.save(workspace=self.workspace)
