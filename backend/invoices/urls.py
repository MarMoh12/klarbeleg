from django.urls import path
from rest_framework.routers import SimpleRouter

from invoices.views import InvoiceViewSet, OverviewView, SupplierViewSet

router = SimpleRouter()
router.register("invoices", InvoiceViewSet)
router.register("suppliers", SupplierViewSet)

urlpatterns = [path("overview/", OverviewView.as_view()), *router.urls]
