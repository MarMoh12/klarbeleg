from django.urls import path
from rest_framework.routers import SimpleRouter

from invoices.views import AccountViewSet, CostCenterViewSet, InvoiceViewSet, OverviewView, SupplierViewSet

router = SimpleRouter()
router.register("invoices", InvoiceViewSet)
router.register("suppliers", SupplierViewSet)
router.register("cost-centers", CostCenterViewSet)
router.register("accounts", AccountViewSet)

urlpatterns = [path("overview/", OverviewView.as_view()), *router.urls]
