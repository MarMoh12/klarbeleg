"""Geschäftsregeln rund um Beträge und Fristen. Ohne Datenbank, damit leicht zu prüfen."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

DISCOUNT_WARNING_DAYS = 5
UPCOMING_DAYS = 14

CENT = Decimal("0.01")


def round_money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def discount_amount(gross: Decimal | None, percent: Decimal | None) -> Decimal | None:
    """Betrag, den das Unternehmen bei Zahlung innerhalb der Skontofrist spart."""
    if gross is None or not percent:
        return None
    return round_money(gross * percent / 100)


def is_overdue(*, due_date: date | None, is_open: bool, today: date) -> bool:
    """Überfällig ist eine offene Rechnung erst am Tag nach der Fälligkeit."""
    return is_open and due_date is not None and due_date < today


def is_discount_at_risk(
    *, discount_until: date | None, percent: Decimal | None, is_open: bool, today: date
) -> bool:
    """Skonto ist noch möglich, die Frist endet aber in den nächsten Tagen."""
    if not is_open or not percent or discount_until is None:
        return False
    return today <= discount_until <= today + timedelta(days=DISCOUNT_WARNING_DAYS)
