from django.urls import path
from rest_framework.routers import SimpleRouter

from workspaces.views import CompanySettingsView, LoginView, LogoutView, SessionView, UserViewSet

router = SimpleRouter()
router.register("users", UserViewSet)

urlpatterns = [
    path("session/", SessionView.as_view()),
    path("company/", CompanySettingsView.as_view()),
    path("session/login/", LoginView.as_view()),
    path("session/logout/", LogoutView.as_view()),
    *router.urls,
]
