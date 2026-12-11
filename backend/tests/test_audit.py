import pytest
from django.db import DatabaseError, transaction

from audit.models import AuditEntry
from workspaces.services import delete_workspace


def test_entries_cannot_be_changed(user):
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEntry.objects.update(actor_name="Jemand anderes")


def test_entries_cannot_be_deleted(user):
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEntry.objects.all().delete()


def test_invoice_with_history_cannot_be_deleted(user):
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEntry.objects.all()[0].invoice.delete()


def test_whole_workspace_can_be_deleted(user, stranger):
    delete_workspace(user.workspace)
    assert AuditEntry.objects.filter(workspace=stranger.workspace).exists()
    assert not AuditEntry.objects.exclude(workspace=stranger.workspace).exists()
