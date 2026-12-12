import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from demo.services import start_demo
from workspaces.models import User


@pytest.fixture(autouse=True)
def _files(settings, tmp_path):
    settings.FILES_ROOT = tmp_path / "files"


@pytest.fixture(autouse=True)
def _demo_mode(settings, request):
    """Tests laufen im Demo-Modus, außer sie sind mit `customer_mode` markiert."""
    settings.DEMO_MODE = request.node.get_closest_marker("customer_mode") is None


@pytest.fixture
def user(db) -> User:
    """Buchhaltung eines frischen Demo-Unternehmens."""
    cache.clear()
    return start_demo()


@pytest.fixture
def stranger(db) -> User:
    """Buchhaltung eines anderen Unternehmens."""
    return start_demo()


@pytest.fixture
def api(user) -> APIClient:
    return client_for(user)


def client_for(user: User) -> APIClient:
    client = APIClient()
    client.force_login(user)
    return client


def colleague(user: User, role: str) -> User:
    return user.workspace.users.filter(role=role)[0]
