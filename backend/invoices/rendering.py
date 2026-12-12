"""Erzeugt eine Rechnung als PDF. Für Beispieldaten und zur Ansicht von reinen XML-Rechnungen."""

from decimal import Decimal
from pathlib import Path

from fpdf import FPDF

from invoices.extraction import ExtractedInvoice

FONTS = Path("/usr/share/fonts/truetype/liberation")
GREY = (95, 99, 110)
LIGHT = (238, 240, 244)


def de_amount(value: Decimal | None) -> str:
    if value is None:
        return ""
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def de_quantity(value: Decimal) -> str:
    text = f"{value.normalize():f}"
    return text.replace(".", ",")


def de_date(value: object) -> str:
    return value.strftime("%d.%m.%Y") if value else ""  # type: ignore[attr-defined]


def spaced_iban(iban: str) -> str:
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))


def render_invoice(
    data: ExtractedInvoice,
    *,
    accent: tuple[int, int, int] = (15, 45, 87),
    heading: str = "Rechnung",
    banner: str = "",
) -> bytes:
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_creator("Klarbeleg")
    pdf.set_title(f"{heading} {data.number}")
    pdf.add_font("Sans", "", FONTS / "LiberationSans-Regular.ttf")
    pdf.add_font("Sans", "B", FONTS / "LiberationSans-Bold.ttf")
    pdf.set_margins(20, 16, 20)
    pdf.set_auto_page_break(True, margin=30)
    pdf.add_page()

    if banner:
        pdf.set_fill_color(*LIGHT)
        pdf.set_font("Sans", "", 8)
        pdf.set_text_color(*GREY)
        pdf.cell(0, 6, banner, fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    pdf.set_text_color(*accent)
    pdf.set_font("Sans", "B", 17)
    pdf.cell(0, 9, data.supplier_name, new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*accent)
    pdf.set_line_width(0.6)
    pdf.line(20, pdf.get_y() + 1, 190, pdf.get_y() + 1)

    top = 46
    pdf.set_xy(20, top)
    pdf.set_text_color(*GREY)
    pdf.set_font("Sans", "", 7)
    sender = f"{data.supplier_name}, {data.supplier_street}, {data.supplier_postal_code} {data.supplier_city}"
    pdf.cell(95, 4, sender, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Sans", "", 10)
    for line in (
        data.buyer_name,
        data.buyer_street,
        f"{data.buyer_postal_code} {data.buyer_city}".strip(),
    ):
        pdf.cell(95, 5, line, new_x="LMARGIN", new_y="NEXT")

    facts = [
        ("Rechnungsnummer", data.number),
        ("Rechnungsdatum", de_date(data.invoice_date)),
        ("Leistungsdatum", de_date(data.service_date)),
        ("USt-IdNr.", data.supplier_vat_id),
    ]
    pdf.set_y(top)
    for label, value in facts:
        if not value:
            continue
        pdf.set_x(122)
        pdf.set_font("Sans", "", 9)
        pdf.set_text_color(*GREY)
        pdf.cell(32, 5, label)
        pdf.set_text_color(20, 20, 20)
        pdf.cell(36, 5, value, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(84)
    pdf.set_font("Sans", "B", 15)
    pdf.cell(0, 8, f"{heading} {data.number}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    widths = (12, 82, 20, 28, 28)
    pdf.set_font("Sans", "B", 9)
    pdf.set_fill_color(*LIGHT)
    for width, title, align in zip(
        widths, ("Pos.", "Bezeichnung", "Menge", "Einzelpreis", "Betrag"), "LLRRR", strict=True
    ):
        pdf.cell(width, 7, title, fill=True, align=align)
    pdf.ln()
    pdf.set_font("Sans", "", 9.5)
    for position, item in enumerate(data.lines, start=1):
        pdf.cell(widths[0], 7, str(position))
        pdf.cell(widths[1], 7, item.description[:60])
        pdf.cell(widths[2], 7, de_quantity(item.quantity), align="R")
        pdf.cell(widths[3], 7, f"{de_amount(item.unit_price)} €", align="R")
        pdf.cell(widths[4], 7, f"{de_amount(item.net_amount)} €", align="R")
        pdf.ln()
    pdf.set_draw_color(200, 203, 210)
    pdf.set_line_width(0.2)
    pdf.line(20, pdf.get_y() + 1, 190, pdf.get_y() + 1)
    pdf.ln(3)

    rates = sorted({line.tax_rate for line in data.lines})
    rate_text = ", ".join(f"{de_quantity(rate)} %" for rate in rates) or "0 %"
    for label, amount, bold in (
        ("Summe netto", data.net_amount, False),
        (f"Umsatzsteuer {rate_text}", data.tax_amount, False),
        ("Rechnungsbetrag", data.gross_amount, True),
    ):
        pdf.set_x(112)
        pdf.set_font("Sans", "B" if bold else "", 11 if bold else 9.5)
        pdf.cell(50, 7, label)
        pdf.cell(28, 7, f"{de_amount(amount)} €", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(8)
    pdf.set_font("Sans", "", 9.5)
    terms = f"Bitte überweisen Sie den Betrag bis zum {de_date(data.due_date)} ohne Abzug."
    if data.discount_percent and data.discount_until:
        terms += (
            f" Bei Zahlung bis zum {de_date(data.discount_until)} gewähren wir "
            f"{de_quantity(data.discount_percent)} % Skonto."
        )
    if rates == [Decimal(0)]:
        terms += " Die Leistung ist von der Umsatzsteuer befreit."
    pdf.multi_cell(170, 5, terms, new_x="LMARGIN", new_y="NEXT")

    # Die Fußzeile steht im unteren Rand und darf keinen Seitenumbruch auslösen.
    pdf.set_auto_page_break(False)
    pdf.set_y(-26)
    pdf.set_draw_color(200, 203, 210)
    pdf.line(20, pdf.get_y(), 190, pdf.get_y())
    pdf.ln(2)
    pdf.set_font("Sans", "", 8)
    pdf.set_text_color(*GREY)
    pdf.cell(85, 4, data.supplier_name)
    pdf.cell(85, 4, f"IBAN {spaced_iban(data.iban)}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(85, 4, f"{data.supplier_street}, {data.supplier_postal_code} {data.supplier_city}")
    pdf.cell(85, 4, "Alle Angaben sind erfunden.", align="R")
    return bytes(pdf.output())
