from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse

CSP = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
# Cloudflare Turnstile braucht ein Skript und einen Rahmen von challenges.cloudflare.com.
TURNSTILE = "https://challenges.cloudflare.com"
CSP_WITH_TURNSTILE = f"{CSP}; script-src 'self' {TURNSTILE}; frame-src {TURNSTILE}"


class ContentSecurityPolicyMiddleware:
    """Erlaubt dem Browser nur Inhalte von der eigenen Adresse."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        response["Content-Security-Policy"] = CSP_WITH_TURNSTILE if settings.TURNSTILE_SITE_KEY else CSP
        return response
