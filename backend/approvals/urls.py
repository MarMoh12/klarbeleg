from django.urls import path
from rest_framework.routers import SimpleRouter

from approvals.views import ApprovalLinkPageView, ApprovalLinkView, ApprovalRuleViewSet, MyApprovalsView

router = SimpleRouter()
router.register("approval-rules", ApprovalRuleViewSet)

urlpatterns = [
    path("approvals/mine/", MyApprovalsView.as_view()),
    path("approvals/link/<str:token>/", ApprovalLinkView.as_view()),
    path("approvals/link/<str:token>/pages/<int:number>/", ApprovalLinkPageView.as_view()),
    *router.urls,
]
