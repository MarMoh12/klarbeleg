from datetime import date
from decimal import Decimal

import pytest
from django.utils import timezone

from invoices import rules
from invoices.models import Invoice

TODAY = date(2030, 3, 15)


@pytest.mark.parametrize(
    ("gross", "percent", "expected"),
    [
        ("1000.00", "3", "30.00"),
        ("2806.67", "3", "84.20"),
        ("33.50", "3", "1.01"),  # 1,005 wird kaufmännisch aufgerundet
    ],
)
def test_discount_amount(gross, percent, expected):
    assert rules.discount_amount(Decimal(gross), Decimal(percent)) == Decimal(expected)


def test_no_discount_without_percent_or_amount():
    assert rules.discount_amount(Decimal(100), None) is None
    assert rules.discount_amount(None, Decimal(3)) is None


@pytest.mark.parametrize(
    ("due", "is_open", "expected"),
    [
        (date(2030, 3, 14), True, True),
        (date(2030, 3, 15), True, False),  # am Fälligkeitstag noch rechtzeitig
        (date(2030, 3, 14), False, False),
        (None, True, False),
    ],
)
def test_overdue(due, is_open, expected):
    assert rules.is_overdue(due_date=due, is_open=is_open, today=TODAY) is expected


@pytest.mark.parametrize(
    ("until", "percent", "is_open", "expected"),
    [
        (date(2030, 3, 15), "2", True, True),
        (date(2030, 3, 20), "2", True, True),
        (date(2030, 3, 21), "2", True, False),
        (date(2030, 3, 14), "2", True, False),
        (date(2030, 3, 16), "0", True, False),
        (date(2030, 3, 16), "2", False, False),
    ],
)
def test_discount_at_risk(until, percent, is_open, expected):
    result = rules.is_discount_at_risk(
        discount_until=until, percent=Decimal(percent), is_open=is_open, today=TODAY
    )
    assert result is expected


def test_database_queries_follow_the_same_rules(user):
    """Listen und Einzelansicht dürfen sich nicht widersprechen."""
    today = timezone.localdate()
    invoices = Invoice.objects.for_workspace(user.workspace)
    overdue = {
        i.pk
        for i in invoices
        if rules.is_overdue(due_date=i.due_date, is_open=i.is_open, today=today)
    }
    at_risk = {
        i.pk
        for i in invoices
        if rules.is_discount_at_risk(
            discount_until=i.discount_until,
            percent=i.discount_percent,
            is_open=i.is_open,
            today=today,
        )
    }
    assert overdue and at_risk
    assert {i.pk for i in invoices.overdue(today)} == overdue
    assert {i.pk for i in invoices.discount_at_risk(today)} == at_risk
