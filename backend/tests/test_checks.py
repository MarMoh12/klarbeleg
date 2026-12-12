from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from demo.services import demo_iban, demo_vat_id
from invoices import checks
from invoices.checks import Level, run_checks
from invoices.models import Invoice, InvoiceLine, InvoiceStatus, Supplier

# Beispieldaten sind relativ zu heute, die Prüfungen also auch.
TODAY = timezone.localdate()


@pytest.fixture
def invoice(user) -> Invoice:
    """Eine einwandfreie Rechnung eines Lieferanten mit Vorgeschichte."""
    return Invoice.objects.for_workspace(user.workspace).get(number="EW-88213")


def codes(invoice: Invoice, today: date = TODAY) -> set[str]:
    return {finding.code for finding in run_checks(invoice, today)}


def copy(invoice: Invoice, **changes) -> Invoice:
    clone = Invoice.objects.get(pk=invoice.pk)
    clone.pk = None
    clone.id = None
    clone._state.adding = True
    clone.received_at = invoice.received_at + timedelta(hours=1)
    for key, value in changes.items():
        setattr(clone, key, value)
    clone.save()
    for line in invoice.lines.all():
        line.pk = None
        line.invoice = clone
        line.save()
    return clone


def test_clean_invoice_has_no_findings(invoice):
    assert codes(invoice) == set()


def test_all_sample_invoices_are_clean_except_the_prepared_cases(user):
    """Die Beispieldaten selbst sollen keine Fehlalarme auslösen."""
    today = timezone.localdate()
    for invoice in Invoice.objects.for_workspace(user.workspace):
        allowed = {"discount", "overdue"} | ({"unusual_amount"} if invoice.number == "Q-55041" else set())
        assert codes(invoice, today) <= allowed, invoice.number


def test_duplicate_is_blocked_and_points_to_original(invoice):
    duplicate = copy(invoice, number=" ew-88213 ")
    findings = run_checks(duplicate, TODAY)
    assert findings[0].code == "duplicate"
    assert findings[0].level == Level.BLOCK
    assert findings[0].related == str(invoice.pk)
    assert "schon am" in findings[0].title
    # Das Original bleibt unauffällig.
    assert "duplicate" not in codes(invoice)


def test_rejected_invoices_do_not_count_as_original(invoice):
    duplicate = copy(invoice)
    Invoice.objects.filter(pk=invoice.pk).update(status=InvoiceStatus.REJECTED)
    assert "duplicate" not in codes(duplicate)


def test_same_number_from_other_supplier_is_fine(invoice, user):
    other = Supplier.objects.for_workspace(user.workspace).exclude(pk=invoice.supplier_id).first()
    assert "duplicate" not in codes(copy(invoice, supplier=other))


def test_similar_amount_and_date_is_a_warning(invoice):
    similar = copy(invoice, number="EW-99999", invoice_date=invoice.invoice_date + timedelta(days=3))
    assert "similar" in codes(similar)
    far = copy(invoice, number="EW-99998", invoice_date=invoice.invoice_date + timedelta(days=30))
    assert "similar" not in codes(far)


def test_wrong_gross_shows_calculation(invoice):
    invoice.gross_amount += Decimal("27.00")
    finding = next(f for f in run_checks(invoice, TODAY) if f.code == "gross")
    assert "Rechenweg" in finding.action
    assert "=" in finding.action


def test_lines_that_do_not_add_up(invoice):
    line = invoice.lines.first()
    InvoiceLine.objects.filter(pk=line.pk).update(net_amount=line.net_amount + 100)
    assert "lines_sum" in codes(invoice)


def test_wrong_tax(invoice):
    invoice.tax_amount -= Decimal("10.00")
    invoice.gross_amount -= Decimal("10.00")
    assert codes(invoice) == {"tax"}


def test_rounding_cents_are_tolerated(invoice):
    invoice.tax_amount += Decimal("0.01")
    invoice.gross_amount += Decimal("0.01")
    assert codes(invoice) == set()


def test_missing_mandatory_details_are_named(invoice):
    invoice.service_date = None
    Supplier.objects.filter(pk=invoice.supplier_id).update(vat_id="")
    invoice.refresh_from_db(fields=["supplier"])
    invoice.service_date = None
    finding = next(f for f in run_checks(invoice, TODAY) if f.code == "mandatory")
    assert "Leistungsdatum" in finding.title
    assert "USt-IdNr." in finding.title


def test_small_invoices_need_fewer_details(invoice):
    Supplier.objects.filter(pk=invoice.supplier_id).update(vat_id="")
    invoice.refresh_from_db(fields=["supplier"])
    invoice.service_date = None
    invoice.net_amount, invoice.tax_amount, invoice.gross_amount = (
        Decimal("100.00"),
        Decimal("19.00"),
        Decimal("119.00"),
    )
    assert "mandatory" not in codes(invoice)


def test_changed_iban_is_flagged(invoice):
    invoice.iban = demo_iban(424242)
    findings = run_checks(invoice, TODAY)
    assert [f.code for f in findings] == ["iban_changed"]
    assert checks.needs_second_approver(findings)
    assert "zwei Personen" in findings[0].action


def test_unknown_supplier_iban_is_not_flagged(invoice):
    invoice.supplier.ibans.all().delete()
    invoice.iban = demo_iban(424242)
    assert "iban_changed" not in codes(invoice)


def test_invalid_iban_and_vat_id(invoice):
    invoice.iban = invoice.iban[:-1] + ("0" if invoice.iban[-1] != "0" else "1")
    Supplier.objects.filter(pk=invoice.supplier_id).update(vat_id="DE000000002")
    invoice.refresh_from_db(fields=["supplier"])
    found = codes(invoice)
    assert {"iban_invalid", "vat_id_invalid"} <= found


def test_vat_id_format():
    valid = demo_vat_id(7)
    wrong_digit = valid[:-1] + str((int(valid[-1]) + 1) % 10)
    assert checks.is_valid_vat_id(valid)
    assert checks.is_valid_vat_id(f"{valid[:5]} {valid[5:]}")
    assert not checks.is_valid_vat_id(wrong_digit)
    assert not checks.is_valid_vat_id("DE12345")
    assert checks.is_valid_vat_id("ATU12345678")


def test_unusually_high_amount(user):
    invoice = Invoice.objects.for_workspace(user.workspace).get(number="Q-55128")
    assert "unusual_amount" not in codes(invoice)
    invoice.gross_amount *= 10
    assert "unusual_amount" in codes(invoice)


def test_discount_hint_with_amount_and_day(invoice):
    invoice.discount_percent = Decimal(3)
    invoice.discount_until = TODAY + timedelta(days=1)
    finding = next(f for f in run_checks(invoice, TODAY) if f.code == "discount")
    assert finding.title.startswith("Zahlung morgen sichert")
    assert "€ Skonto" in finding.title
    invoice.discount_until = TODAY - timedelta(days=1)
    assert "discount" not in codes(invoice)


def test_overdue(invoice):
    assert "overdue" in codes(invoice, invoice.due_date + timedelta(days=1))
    assert "overdue" not in codes(invoice, invoice.due_date)


def test_nothing_is_checked_while_reading(invoice):
    invoice.status = InvoiceStatus.READING
    invoice.gross_amount = Decimal(1)
    assert run_checks(invoice, TODAY) == []


def test_blocked_invoice_cannot_be_submitted(api, invoice):
    duplicate = copy(invoice, status=InvoiceStatus.REVIEW)
    response = api.post(f"/api/invoices/{duplicate.pk}/submit/")
    assert response.status_code == 400
    assert "gesperrt" in response.data["detail"]


def test_duplicate_can_be_rejected(api, invoice):
    duplicate = copy(invoice, status=InvoiceStatus.REVIEW)
    response = api.post(f"/api/invoices/{duplicate.pk}/reject/", {"reason": "Dublette"}, format="json")
    assert response.data["status"] == "rejected"
    assert response.data["audit_entries"][-1]["note"] == "Dublette"


def test_findings_are_part_of_the_detail(api, invoice):
    invoice.iban = demo_iban(424242)
    invoice.save()
    findings = api.get(f"/api/invoices/{invoice.pk}/").data["findings"]
    assert findings[0]["code"] == "iban_changed"
    assert findings[0]["level"] == "warning"
