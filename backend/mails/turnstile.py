"""Bot-Schutz mit Cloudflare Turnstile, bevor ein Code verschickt wird."""

import json
import urllib.parse
import urllib.request

from django.conf import settings

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def is_required() -> bool:
    return bool(settings.TURNSTILE_SECRET_KEY)


def verify(token: str, remote_ip: str | None) -> bool:
    if not is_required():
        return True
    data = urllib.parse.urlencode(
        {"secret": settings.TURNSTILE_SECRET_KEY, "response": token, "remoteip": remote_ip or ""}
    ).encode()
    try:
        with urllib.request.urlopen(VERIFY_URL, data=data, timeout=10) as response:
            return bool(json.load(response).get("success"))
    except OSError:
        return False
