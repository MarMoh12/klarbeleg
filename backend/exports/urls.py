from rest_framework.routers import SimpleRouter

from exports.views import ExportViewSet

router = SimpleRouter()
router.register("exports", ExportViewSet)

urlpatterns = router.urls
