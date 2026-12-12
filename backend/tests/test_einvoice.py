from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from facturx import xml_check_xsd

from invoices.einvoice import NotAnInvoice, build_cii, embedded_xml, parse
from invoices.extraction import ExtractedInvoice, ExtractedLine
from invoices.rendering import render_invoice

DATA = ExtractedInvoice(
    supplier_name="Ebertswind Rohr und Kupfer GmbH",
    supplier_street="Industrieweg 22",
    supplier_postal_code="00460",
    supplier_city="Ebertsau",
    supplier_vat_id="DE000000004",
    buyer_name="Haselbrück Gebäudetechnik GmbH",
    buyer_street="Am Wehr 8",
    buyer_postal_code="00120",
    buyer_city="Talbrück",
    number="EW-88107",
    invoice_date=date(2030, 3, 1),
    service_date=date(2030, 2, 27),
    due_date=date(2030, 3, 31),
    net_amount=Decimal("2358.57"),
    tax_amount=Decimal("448.13"),
    gross_amount=Decimal("2806.70"),
    discount_percent=Decimal("3.00"),
    discount_days=10,
    iban="DE68000000000000004468",
    lines=[
        ExtractedLine(
            "Rohrschellen-Sortiment", Decimal(25), Decimal("46.20"), Decimal("1155.00"), Decimal(19)
        ),
        ExtractedLine("Verbundrohr 16 mm", Decimal(9), Decimal("133.73"), Decimal("1203.57"), Decimal(19)),
    ],
)

UBL = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0</cbc:CustomizationID>
  <cbc:ID>R-2030-117</cbc:ID>
  <cbc:IssueDate>2030-03-01</cbc:IssueDate>
  <cbc:DueDate>2030-03-15</cbc:DueDate>
  <cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>
  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty><cac:Party>
    <cac:PostalAddress><cbc:StreetName>Lindenkamp 4</cbc:StreetName><cbc:CityName>Talbrück</cbc:CityName><cbc:PostalZone>00121</cbc:PostalZone></cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>DE000000001</cbc:CompanyID></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>Quillmann Bürobedarf GmbH</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party>
    <cac:PartyLegalEntity><cbc:RegistrationName>Haselbrück Gebäudetechnik GmbH</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingCustomerParty>
  <cac:Delivery><cbc:ActualDeliveryDate>2030-02-28</cbc:ActualDeliveryDate></cac:Delivery>
  <cac:PaymentMeans><cbc:PaymentMeansCode>58</cbc:PaymentMeansCode>
    <cac:PayeeFinancialAccount><cbc:ID>DE44 0000 0000 0000 0011 17</cbc:ID></cac:PayeeFinancialAccount></cac:PaymentMeans>
  <cac:PaymentTerms><cbc:Note>#SKONTO#TAGE=7#PROZENT=2.00#</cbc:Note></cac:PaymentTerms>
  <cac:TaxTotal><cbc:TaxAmount currencyID="EUR">47.31</cbc:TaxAmount></cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="EUR">249.00</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="EUR">249.00</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="EUR">296.31</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="EUR">296.31</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
  <cac:InvoiceLine><cbc:ID>1</cbc:ID><cbc:InvoicedQuantity unitCode="H87">10</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount currencyID="EUR">249.00</cbc:LineExtensionAmount>
    <cac:Item><cbc:Name>Kopierpapier A4, Karton</cbc:Name><cac:ClassifiedTaxCategory><cbc:Percent>19</cbc:Percent></cac:ClassifiedTaxCategory></cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="EUR">24.90</cbc:PriceAmount></cac:Price>
  </cac:InvoiceLine>
</Invoice>
""".encode()


def test_generated_zugferd_xml_matches_the_schema():
    xml_check_xsd(build_cii(DATA), flavor="factur-x", level="en16931")


def test_cii_is_read_exactly():
    assert parse(build_cii(DATA)) == DATA


def test_zugferd_pdf_round_trip():
    from facturx import generate_from_binary

    pdf = generate_from_binary(render_invoice(DATA), build_cii(DATA), check_xsd=False)
    xml = embedded_xml(bytes(pdf))
    assert xml is not None
    assert parse(xml) == DATA


def test_plain_pdf_has_no_einvoice():
    assert embedded_xml(render_invoice(DATA)) is None
    assert embedded_xml(b"kein pdf") is None


def test_xrechnung_ubl_is_read_exactly():
    data = parse(UBL)
    assert data.supplier_name == "Quillmann Bürobedarf GmbH"
    assert data.supplier_vat_id == "DE000000001"
    assert data.number == "R-2030-117"
    assert data.invoice_date == date(2030, 3, 1)
    assert data.service_date == date(2030, 2, 28)
    assert data.due_date == date(2030, 3, 15)
    assert (data.net_amount, data.tax_amount, data.gross_amount) == (
        Decimal("249.00"),
        Decimal("47.31"),
        Decimal("296.31"),
    )
    assert data.iban == "DE44000000000000001117"
    assert data.discount_percent == Decimal("2.00")
    assert data.discount_until == date(2030, 3, 8)
    assert data.lines[0].description == "Kopierpapier A4, Karton"
    assert data.lines[0].quantity == Decimal(10)


def test_external_entities_are_refused():
    evil = b"""<?xml version="1.0"?>
<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">&e;</Invoice>"""
    with pytest.raises(NotAnInvoice):
        parse(evil)


def test_other_xml_is_not_an_invoice():
    with pytest.raises(NotAnInvoice):
        parse(b"<html><body>Hallo</body></html>")


def test_pdf_text_layer_contains_all_values():
    from invoices.textlayer import extract_words, locate

    words = extract_words(render_invoice(DATA))
    for value in (DATA.number, DATA.invoice_date, DATA.gross_amount, DATA.iban, DATA.supplier_name):
        assert locate(words, value) is not None, value
    total = locate(words, DATA.gross_amount, last=True)
    first = locate(words, DATA.gross_amount)
    assert total is not None and first is not None


def test_rendered_invoice_has_one_page():
    import pypdfium2 as pdfium

    assert len(pdfium.PdfDocument(render_invoice(DATA))) == 1


def test_unknown_values_are_not_located():
    from invoices.textlayer import extract_words, locate

    words = extract_words(render_invoice(DATA))
    assert locate(words, "XY-999") is None
    assert locate(words, Decimal("1.23")) is None


def test_wrong_pdf_is_harmless():
    assert embedded_xml(BytesIO(b"%PDF-1.4 kaputt").getvalue()) is None
