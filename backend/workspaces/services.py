from django.db import transaction

from audit.models import allow_audit_purge
from invoices.intake import remove_workspace_files
from workspaces.models import Role, User, Workspace


class LastAdminError(Exception):
    """Ohne Administration wäre das Unternehmen ausgesperrt."""


@transaction.atomic
def delete_workspace(workspace: Workspace) -> None:
    """Löscht ein Unternehmen mit allen Daten. Nur so lassen sich Protokolleinträge entfernen."""
    allow_audit_purge()
    workspace_id = workspace.pk
    workspace.delete()
    transaction.on_commit(lambda: remove_workspace_files(workspace_id))


def ensure_admin_remains(user: User, *, role: str, is_active: bool) -> None:
    """Verhindert, dass die letzte aktive Administration herabgestuft oder abgeschaltet wird."""
    if role == Role.ADMIN and is_active:
        return
    # Die Sperre verhindert, dass sich zwei Administratoren gleichzeitig gegenseitig entfernen.
    admins = list(
        User.objects.select_for_update().filter(workspace=user.workspace, role=Role.ADMIN, is_active=True)
    )
    if [admin.pk for admin in admins] == [user.pk]:
        raise LastAdminError


@transaction.atomic
def create_company(*, name: str, email: str, password: str, first_name: str, last_name: str) -> Workspace:
    """Richtet im Kundenbetrieb das Unternehmen mit seiner ersten Administration ein."""
    workspace = Workspace.objects.create(name=name)
    email = email.strip().lower()
    User.objects.create_user(
        username=email,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        workspace=workspace,
        role=Role.ADMIN,
    )
    return workspace
