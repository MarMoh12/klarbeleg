from django.urls import path

from demo.views import ResetDemoView, StartDemoView, SwitchUserView

urlpatterns = [
    path("demo/start/", StartDemoView.as_view()),
    path("demo/reset/", ResetDemoView.as_view()),
    path("demo/switch-user/", SwitchUserView.as_view()),
]
