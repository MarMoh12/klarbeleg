from django.conf import settings
from django.db import connection
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_safe


@require_safe
def health(request: HttpRequest) -> JsonResponse:
    connection.ensure_connection()
    return JsonResponse({"status": "ok"})


def not_found(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"detail": "Nicht gefunden."}, status=404)


@require_safe
def single_page_app(request: HttpRequest) -> HttpResponse:
    """Liefert die Oberfläche aus. Welche Seite gezeigt wird, entscheidet der Browser."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise Http404("Die Oberfläche ist nicht gebaut.")
    response = HttpResponse(index.read_bytes(), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    return response
