"""E-Rechnungen lesen und erzeugen: ZUGFeRD/Factur-X und XRechnung (CII und UBL).

Gelesen wird ohne KI direkt aus den strukturierten Daten. Externe Entitäten und DTDs sind
verboten (defusedxml). Eine vollständige Prüfung nach den XRechnung-Regeln findet nicht statt.
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from xml.etree.ElementTree import Element, SubElement, tostring

from defusedxml import ElementTree
from facturx import get_facturx_xml_from_pdf

from invoices.extraction import ExtractedInvoice, ExtractedLine, normalize_iban

CII = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
}
UBL = {
    "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}
CII_ROOT = f"{{{CII['rsm']}}}CrossIndustryInvoice"
UBL_ROOT = f"{{{UBL['inv']}}}Invoice"

# Skonto in XRechnung: #SKONTO#TAGE=14#PROZENT=2.00#
SKONTO = re.compile(r"#SKONTO#TAGE=(\d+)#PROZENT=(\d+(?:\.\d+)?)#")


class NotAnInvoice(Exception):
    """Die Datei enthält keine lesbare E-Rechnung."""


def embedded_xml(pdf: bytes) -> bytes | None:
    """Die in einer ZUGFeRD- oder Factur-X-Datei eingebettete XML-Rechnung, sonst None."""
    try:
        _, xml = get_facturx_xml_from_pdf(BytesIO(pdf), check_xsd=False)
    except Exception:  # Die Bibliothek wirft je nach Defekt unterschiedliche Fehler.
        return None
    return xml or None


def is_einvoice_xml(xml: bytes) -> bool:
    try:
        root = ElementTree.fromstring(xml, forbid_dtd=True)
    except Exception:
        return False
    return root.tag in {CII_ROOT, UBL_ROOT}


def parse(xml: bytes) -> ExtractedInvoice:
    try:
        root = ElementTree.fromstring(xml, forbid_dtd=True)
    except Exception as error:
        raise NotAnInvoice("Die XML-Datei lässt sich nicht lesen.") from error
    if root.tag == CII_ROOT:
        return parse_cii(root)
    if root.tag == UBL_ROOT:
        return parse_ubl(root)
    raise NotAnInvoice("Die XML-Datei ist keine E-Rechnung im Format CII oder UBL.")


def _text(element: Element | None, path: str, ns: dict[str, str]) -> str:
    found = element.find(path, ns) if element is not None else None
    return (found.text or "").strip() if found is not None else ""


def _amount(text: str) -> Decimal | None:
    try:
        return Decimal(text) if text else None
    except InvalidOperation:
        return None


def _date(text: str, pattern: str) -> date | None:
    try:
        return datetime.strptime(text, pattern).date() if text else None
    except ValueError:
        return None


def _skonto(text: str) -> tuple[Decimal | None, int | None]:
    match = SKONTO.search(text)
    if not match:
        return None, None
    return Decimal(match.group(2)), int(match.group(1))


def parse_cii(root: Element) -> ExtractedInvoice:
    ns = CII
    trade = root.find("rsm:SupplyChainTradeTransaction", ns)
    agreement = trade.find("ram:ApplicableHeaderTradeAgreement", ns) if trade is not None else None
    settlement = trade.find("ram:ApplicableHeaderTradeSettlement", ns) if trade is not None else None
    seller = agreement.find("ram:SellerTradeParty", ns) if agreement is not None else None
    buyer = agreement.find("ram:BuyerTradeParty", ns) if agreement is not None else None
    totals = (
        settlement.find("ram:SpecifiedTradeSettlementHeaderMonetarySummation", ns)
        if settlement is not None
        else None
    )
    terms = settlement.find("ram:SpecifiedTradePaymentTerms", ns) if settlement is not None else None
    vat_id = ""
    for registration in seller.findall("ram:SpecifiedTaxRegistration", ns) if seller is not None else []:
        identifier = registration.find("ram:ID", ns)
        if identifier is not None and identifier.get("schemeID") == "VA":
            vat_id = (identifier.text or "").strip()
    percent, days = _skonto(_text(terms, "ram:Description", ns))
    discount = terms.find("ram:ApplicableTradePaymentDiscountTerms", ns) if terms is not None else None
    if discount is not None and percent is None:
        percent = _amount(_text(discount, "ram:CalculationPercent", ns))
        days_text = _text(discount, "ram:BasisPeriodMeasure", ns)
        days = int(Decimal(days_text)) if days_text else None

    lines = []
    for item in trade.findall("ram:IncludedSupplyChainTradeLineItem", ns) if trade is not None else []:
        quantity = _amount(_text(item, "ram:SpecifiedLineTradeDelivery/ram:BilledQuantity", ns))
        price = _amount(
            _text(item, "ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount", ns)
        )
        settlement_line = "ram:SpecifiedLineTradeSettlement"
        net = _amount(
            _text(
                item,
                f"{settlement_line}/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount",
                ns,
            )
        )
        rate = _amount(_text(item, f"{settlement_line}/ram:ApplicableTradeTax/ram:RateApplicablePercent", ns))
        lines.append(
            ExtractedLine(
                description=_text(item, "ram:SpecifiedTradeProduct/ram:Name", ns),
                quantity=quantity if quantity is not None else Decimal(1),
                unit_price=price if price is not None else (net or Decimal(0)),
                net_amount=net if net is not None else Decimal(0),
                tax_rate=rate if rate is not None else Decimal(0),
            )
        )

    address = "ram:PostalTradeAddress"
    return ExtractedInvoice(
        supplier_name=_text(seller, "ram:Name", ns),
        supplier_street=_text(seller, f"{address}/ram:LineOne", ns),
        supplier_postal_code=_text(seller, f"{address}/ram:PostcodeCode", ns),
        supplier_city=_text(seller, f"{address}/ram:CityName", ns),
        supplier_vat_id=vat_id,
        buyer_name=_text(buyer, "ram:Name", ns),
        buyer_street=_text(buyer, f"{address}/ram:LineOne", ns),
        buyer_postal_code=_text(buyer, f"{address}/ram:PostcodeCode", ns),
        buyer_city=_text(buyer, f"{address}/ram:CityName", ns),
        number=_text(root, "rsm:ExchangedDocument/ram:ID", ns),
        invoice_date=_date(
            _text(root, "rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString", ns), "%Y%m%d"
        ),
        service_date=_date(
            _text(
                trade,
                "ram:ApplicableHeaderTradeDelivery/ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime/udt:DateTimeString",
                ns,
            ),
            "%Y%m%d",
        ),
        due_date=_date(_text(terms, "ram:DueDateDateTime/udt:DateTimeString", ns), "%Y%m%d"),
        net_amount=_amount(_text(totals, "ram:TaxBasisTotalAmount", ns)),
        tax_amount=_amount(_text(totals, "ram:TaxTotalAmount", ns)),
        gross_amount=_amount(_text(totals, "ram:GrandTotalAmount", ns)),
        discount_percent=percent,
        discount_days=days,
        iban=normalize_iban(
            _text(
                settlement,
                "ram:SpecifiedTradeSettlementPaymentMeans/ram:PayeePartyCreditorFinancialAccount/ram:IBANID",
                ns,
            )
        ),
        currency=_text(settlement, "ram:InvoiceCurrencyCode", ns) or "EUR",
        lines=lines,
    )


def parse_ubl(root: Element) -> ExtractedInvoice:
    ns = UBL
    party = root.find("cac:AccountingSupplierParty/cac:Party", ns)
    buyer = root.find("cac:AccountingCustomerParty/cac:Party", ns)
    totals = root.find("cac:LegalMonetaryTotal", ns)
    percent, days = _skonto(_text(root, "cac:PaymentTerms/cbc:Note", ns))
    lines = []
    for item in root.findall("cac:InvoiceLine", ns):
        net = _amount(_text(item, "cbc:LineExtensionAmount", ns)) or Decimal(0)
        lines.append(
            ExtractedLine(
                description=_text(item, "cac:Item/cbc:Name", ns),
                quantity=_amount(_text(item, "cbc:InvoicedQuantity", ns)) or Decimal(1),
                unit_price=_amount(_text(item, "cac:Price/cbc:PriceAmount", ns)) or net,
                net_amount=net,
                tax_rate=_amount(_text(item, "cac:Item/cac:ClassifiedTaxCategory/cbc:Percent", ns))
                or Decimal(0),
            )
        )
    return ExtractedInvoice(
        supplier_name=_text(party, "cac:PartyName/cbc:Name", ns)
        or _text(party, "cac:PartyLegalEntity/cbc:RegistrationName", ns),
        supplier_street=_text(party, "cac:PostalAddress/cbc:StreetName", ns),
        supplier_postal_code=_text(party, "cac:PostalAddress/cbc:PostalZone", ns),
        supplier_city=_text(party, "cac:PostalAddress/cbc:CityName", ns),
        supplier_vat_id=_text(party, "cac:PartyTaxScheme/cbc:CompanyID", ns),
        buyer_name=_text(buyer, "cac:PartyName/cbc:Name", ns)
        or _text(buyer, "cac:PartyLegalEntity/cbc:RegistrationName", ns),
        buyer_street=_text(buyer, "cac:PostalAddress/cbc:StreetName", ns),
        buyer_postal_code=_text(buyer, "cac:PostalAddress/cbc:PostalZone", ns),
        buyer_city=_text(buyer, "cac:PostalAddress/cbc:CityName", ns),
        number=_text(root, "cbc:ID", ns),
        invoice_date=_date(_text(root, "cbc:IssueDate", ns), "%Y-%m-%d"),
        service_date=_date(_text(root, "cac:InvoicePeriod/cbc:EndDate", ns), "%Y-%m-%d")
        or _date(_text(root, "cac:Delivery/cbc:ActualDeliveryDate", ns), "%Y-%m-%d"),
        due_date=_date(_text(root, "cbc:DueDate", ns), "%Y-%m-%d"),
        net_amount=_amount(_text(totals, "cbc:TaxExclusiveAmount", ns)),
        tax_amount=_amount(_text(root, "cac:TaxTotal/cbc:TaxAmount", ns)),
        gross_amount=_amount(_text(totals, "cbc:TaxInclusiveAmount", ns)),
        discount_percent=percent,
        discount_days=days,
        iban=normalize_iban(_text(root, "cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID", ns)),
        currency=_text(root, "cbc:DocumentCurrencyCode", ns) or "EUR",
        lines=lines,
    )


# Erzeugen. Genutzt für die Beispielrechnungen der Demo und für Tests.


def _el(parent: Element, tag: str, text: str | None = None, **attributes: str) -> Element:
    prefix, name = tag.split(":")
    element = SubElement(parent, f"{{{CII[prefix]}}}{name}", attributes)
    if text is not None:
        element.text = text
    return element


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _day(value: date) -> str:
    return value.strftime("%Y%m%d")


def _date_element(parent: Element, tag: str, value: date) -> None:
    _el(_el(parent, tag), "udt:DateTimeString", _day(value), format="102")


def _party(parent: Element, tag: str, name: str, street: str, postal: str, city: str) -> Element:
    party = _el(parent, tag)
    _el(party, "ram:Name", name)
    address = _el(party, "ram:PostalTradeAddress")
    _el(address, "ram:PostcodeCode", postal)
    _el(address, "ram:LineOne", street)
    _el(address, "ram:CityName", city)
    _el(address, "ram:CountryID", "DE")
    return party


def _tax(parent: Element, rate: Decimal, basis: Decimal | None, amount: Decimal | None) -> None:
    tax = _el(parent, "ram:ApplicableTradeTax")
    if amount is not None:
        _el(tax, "ram:CalculatedAmount", _money(amount))
    _el(tax, "ram:TypeCode", "VAT")
    if not rate:
        _el(tax, "ram:ExemptionReason", "Steuerfreie Leistung")
    if basis is not None:
        _el(tax, "ram:BasisAmount", _money(basis))
    _el(tax, "ram:CategoryCode", "S" if rate else "E")
    _el(tax, "ram:RateApplicablePercent", f"{rate:.2f}")


def build_cii(data: ExtractedInvoice) -> bytes:
    """XML im Profil EN 16931 (ZUGFeRD 2 / Factur-X)."""
    assert data.invoice_date and data.due_date  # noqa: S101
    root = Element(CII_ROOT)
    context = _el(root, "rsm:ExchangedDocumentContext")
    _el(_el(context, "ram:GuidelineSpecifiedDocumentContextParameter"), "ram:ID", "urn:cen.eu:en16931:2017")
    document = _el(root, "rsm:ExchangedDocument")
    _el(document, "ram:ID", data.number)
    _el(document, "ram:TypeCode", "380")
    _date_element(document, "ram:IssueDateTime", data.invoice_date)

    trade = _el(root, "rsm:SupplyChainTradeTransaction")
    for position, line in enumerate(data.lines, start=1):
        item = _el(trade, "ram:IncludedSupplyChainTradeLineItem")
        _el(_el(item, "ram:AssociatedDocumentLineDocument"), "ram:LineID", str(position))
        _el(_el(item, "ram:SpecifiedTradeProduct"), "ram:Name", line.description)
        price = _el(_el(item, "ram:SpecifiedLineTradeAgreement"), "ram:NetPriceProductTradePrice")
        _el(price, "ram:ChargeAmount", _money(line.unit_price))
        delivery = _el(item, "ram:SpecifiedLineTradeDelivery")
        _el(delivery, "ram:BilledQuantity", f"{line.quantity.normalize():f}", unitCode="H87")
        settlement_line = _el(item, "ram:SpecifiedLineTradeSettlement")
        _tax(settlement_line, line.tax_rate, None, None)
        line_total = _el(settlement_line, "ram:SpecifiedTradeSettlementLineMonetarySummation")
        _el(line_total, "ram:LineTotalAmount", _money(line.net_amount))

    agreement = _el(trade, "ram:ApplicableHeaderTradeAgreement")
    seller = _party(
        agreement,
        "ram:SellerTradeParty",
        data.supplier_name,
        data.supplier_street,
        data.supplier_postal_code,
        data.supplier_city,
    )
    if data.supplier_vat_id:
        _el(_el(seller, "ram:SpecifiedTaxRegistration"), "ram:ID", data.supplier_vat_id, schemeID="VA")
    _party(
        agreement,
        "ram:BuyerTradeParty",
        data.buyer_name,
        data.buyer_street,
        data.buyer_postal_code,
        data.buyer_city,
    )
    delivery = _el(trade, "ram:ApplicableHeaderTradeDelivery")
    if data.service_date:
        event = _el(delivery, "ram:ActualDeliverySupplyChainEvent")
        _date_element(event, "ram:OccurrenceDateTime", data.service_date)

    settlement = _el(trade, "ram:ApplicableHeaderTradeSettlement")
    _el(settlement, "ram:InvoiceCurrencyCode", data.currency)
    means = _el(settlement, "ram:SpecifiedTradeSettlementPaymentMeans")
    _el(means, "ram:TypeCode", "58")
    _el(_el(means, "ram:PayeePartyCreditorFinancialAccount"), "ram:IBANID", data.iban)
    rates: dict[Decimal, Decimal] = {}
    for line in data.lines:
        rates[line.tax_rate] = rates.get(line.tax_rate, Decimal(0)) + line.net_amount
    for rate, basis in rates.items():
        _tax(settlement, rate, basis, (basis * rate / 100).quantize(Decimal("0.01")))
    terms = _el(settlement, "ram:SpecifiedTradePaymentTerms")
    if data.discount_percent and data.discount_days:
        _el(
            terms,
            "ram:Description",
            f"#SKONTO#TAGE={data.discount_days}#PROZENT={data.discount_percent:.2f}#",
        )
    _date_element(terms, "ram:DueDateDateTime", data.due_date)
    totals = _el(settlement, "ram:SpecifiedTradeSettlementHeaderMonetarySummation")
    assert data.net_amount is not None and data.tax_amount is not None  # noqa: S101
    assert data.gross_amount is not None  # noqa: S101
    _el(totals, "ram:LineTotalAmount", _money(sum((li.net_amount for li in data.lines), Decimal(0))))
    _el(totals, "ram:TaxBasisTotalAmount", _money(data.net_amount))
    _el(totals, "ram:TaxTotalAmount", _money(data.tax_amount), currencyID=data.currency)
    _el(totals, "ram:GrandTotalAmount", _money(data.gross_amount))
    _el(totals, "ram:DuePayableAmount", _money(data.gross_amount))
    return tostring(root, encoding="utf-8", xml_declaration=True)
