from django.urls import path
from rest_framework.routers import SimpleRouter

from mails.views import ConfirmCodeView, MailViewSet, RequestCodeView

router = SimpleRouter()
router.register("mails", MailViewSet)

urlpatterns = [
    path("demo/email/", RequestCodeView.as_view()),
    path("demo/email/confirm/", ConfirmCodeView.as_view()),
    *router.urls,
]
