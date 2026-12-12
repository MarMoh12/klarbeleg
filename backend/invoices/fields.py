"""Felder, deren Herkunft angezeigt wird: E-Rechnung, KI oder Mensch."""

from django.db import models


class Source(models.TextChoices):
    EINVOICE = "einvoice", "E-Rechnung"
    AI = "ai", "KI"
    HUMAN = "human", "Von Hand"


class Certainty(models.TextChoices):
    SURE = "sure", "Sicher"
    CHECK = "check", "Bitte prüfen"
    MISSING = "missing", "Nicht gefunden"


# Feld, Bezeichnung, Pflicht für die Freigabe
FIELDS: list[tuple[str, str, bool]] = [
    ("supplier", "Lieferant", True),
    ("number", "Rechnungsnummer", True),
    ("invoice_date", "Rechnungsdatum", True),
    ("service_date", "Leistungsdatum", False),
    ("due_date", "Fällig am", True),
    ("net_amount", "Netto", True),
    ("tax_amount", "Umsatzsteuer", True),
    ("gross_amount", "Brutto", True),
    ("discount_percent", "Skonto in Prozent", False),
    ("discount_until", "Skonto bis", False),
    ("iban", "IBAN", False),
]
FIELD_NAMES = [name for name, _, _ in FIELDS]
LABELS = {name: label for name, label, _ in FIELDS}
REQUIRED = [name for name, _, required in FIELDS if required]


def sources_for(values: dict[str, object], source: Source) -> dict[str, dict[str, str]]:
    """Herkunft aller Felder nach dem Auslesen.

    Vorhandene Werte sind sicher. Fehlt in einer E-Rechnung eine freiwillige Angabe wie Skonto,
    gibt es sie nicht, sie wurde also nicht übersehen.
    """
    optional = {name for name, _, required in FIELDS if not required}
    result: dict[str, dict[str, str]] = {}
    for name in FIELD_NAMES:
        present = values.get(name) not in (None, "")
        sure = present or (source == Source.EINVOICE and name in optional)
        status = Certainty.SURE if sure else Certainty.MISSING
        result[name] = {"source": str(source), "status": str(status)}
    return result
