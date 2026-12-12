"""Beispieldaten der Demo. Alle Firmen, Personen und Kontodaten sind erfunden.

Datumsangaben sind relativ zu heute, damit die Demo nie veraltet aussieht. Postleitzahlen mit
00 am Anfang und die Bankleitzahl 00000000 sind in Deutschland nicht vergeben.
"""

from dataclasses import dataclass
from decimal import Decimal

from invoices.models import InvoiceStatus as S
from workspaces.models import Role

COMPANY_NAME = "Haselbrück Gebäudetechnik GmbH"
COMPANY_ADDRESS = ("Am Wehr 8", "00120", "Talbrück")

# Kürzel, Vorname, Nachname, Rolle, Funktion
USERS = [
    ("accounting", "Miriam", "Albers", Role.ACCOUNTING, "Buchhaltung"),
    ("lead", "Jonas", "Reimann", Role.APPROVER, "Teamleitung Montage"),
    ("ceo", "Katrin", "Voss", Role.APPROVER, "Geschäftsführung"),
    ("admin", "Tobias", "Lenz", Role.ADMIN, "Büroleitung"),
]
DEFAULT_USER = "accounting"

# Freigaberegeln: ab Betrag, bis Betrag, wer. Bis 500 € die Teamleitung, darüber die
# Geschäftsführung, ab 5.000 € zusätzlich die Teamleitung.
APPROVAL_RULES = [
    ("0", "500", "lead"),
    ("500.01", None, "ceo"),
    ("5000", None, "lead"),
]

# Beispielkonten aus dem SKR03. Die endgültige Zuordnung stimmt ein Betrieb mit seinem Steuerberater ab.
ACCOUNTS = [
    ("3400", "Wareneingang 19 % Vorsteuer"),
    ("4210", "Miete"),
    ("4240", "Gas, Strom, Wasser"),
    ("4250", "Reinigung"),
    ("4360", "Versicherungen"),
    ("4530", "Laufende Kfz-Betriebskosten"),
    ("4540", "Kfz-Reparaturen"),
    ("4806", "Wartungskosten für Hard- und Software"),
    ("4920", "Telefon"),
    ("4930", "Bürobedarf"),
    ("4985", "Werkzeuge und Kleingeräte"),
]
SUPPLIER_ACCOUNTS = {
    "papier": "4930",
    "strom": "4240",
    "software": "4806",
    "rohr": "3400",
    "sanitaer": "3400",
    "reinigung": "4250",
    "auto": "4540",
    "tank": "4530",
    "werkzeug": "4985",
    "telefon": "4920",
    "versicherung": "4360",
    "miete": "4210",
}
# Berater- und Mandantennummer für den DATEV-Export der Demo, kleinste zulässige Werte
DATEV_CONSULTANT = 1001
DATEV_CLIENT = 1

COST_CENTERS = [
    ("100", "Verwaltung"),
    ("200", "Heizung und Sanitär"),
    ("300", "Kundendienst"),
    ("400", "Fuhrpark"),
]

# Kürzel, Name, Bereich, Straße, PLZ, Ort, Kostenstelle
SUPPLIERS = [
    ("papier", "Quillmann Bürobedarf GmbH", "Büro", "Lindenkamp 4", "00121", "Talbrück", "100"),
    ("strom", "Talbrücker Stromwerk AG", "Strom", "Am Umspannwerk 1", "00120", "Talbrück", "100"),
    ("software", "Dattelberg Software GmbH", "Software", "Hofgasse 18", "00455", "Ebertsau", "100"),
    (
        "rohr",
        "Ebertswind Rohr und Kupfer GmbH",
        "Material",
        "Industrieweg 22",
        "00460",
        "Ebertsau",
        "200",
    ),
    (
        "sanitaer",
        "Sanitärgroßhandel Quellmoor KG",
        "Material",
        "Moorstraße 70",
        "00310",
        "Nebelitz",
        "200",
    ),
    (
        "reinigung",
        "Blinkfried Gebäudereinigung",
        "Reinigung",
        "Seifengang 3",
        "00122",
        "Talbrück",
        "100",
    ),
    ("auto", "Autohaus Radlinger", "Fahrzeuge", "Ringallee 55", "00125", "Talbrück", "400"),
    ("tank", "Tankhof Nebelitz", "Kraftstoff", "Landstraße 9", "00311", "Nebelitz", "400"),
    (
        "werkzeug",
        "Werkzeug Hammerthal e.K.",
        "Werkzeug",
        "Schmiedeweg 12",
        "00461",
        "Ebertsau",
        "300",
    ),
    ("telefon", "Fernruf Nordau GmbH", "Telefon", "Sendeplatz 2", "00780", "Nordau", "100"),
    (
        "versicherung",
        "Nordauer Assekuranz AG",
        "Versicherung",
        "Kontorhof 6",
        "00781",
        "Nordau",
        "100",
    ),
    ("miete", "Grundbesitz Lerchenau GbR", "Miete", "Lerchenau 1", "00123", "Talbrück", "100"),
]


@dataclass(frozen=True)
class Sample:
    supplier: str
    number: str
    received_days_ago: int
    payment_days: int
    status: S
    lines: list[tuple[str, str, str]]  # Bezeichnung, Menge, Einzelpreis
    discount: tuple[str, int] | None = None  # Prozent, Tage ab Rechnungsdatum
    tax_rate: Decimal = Decimal(19)
    note: str = ""  # Grund bei Rückfrage oder Ablehnung


INVOICES = [
    # Zu prüfen
    Sample(
        "rohr",
        "EW-88213",
        0,
        30,
        S.REVIEW,
        [
            ("Kupferrohr 22 mm, Stange 5 m", "64", "31.90"),
            ("Pressfitting Bogen 22 mm", "120", "2.64"),
        ],
        ("3", 10),
    ),
    Sample(
        "papier",
        "QB-40517",
        0,
        14,
        S.REVIEW,
        [("Kopierpapier A4, Karton", "8", "24.90"), ("Ordner breit, 10 Stück", "3", "18.40")],
    ),
    Sample("werkzeug", "HT-2291", 1, 14, S.REVIEW, [("Akku-Bohrhammer 18 V", "2", "389.00")], ("2", 7)),
    Sample("tank", "TN-11864", 1, 10, S.REVIEW, [("Diesel, Sammelrechnung", "412.5", "1.39")]),
    Sample(
        "telefon",
        "FN-900713",
        2,
        14,
        S.REVIEW,
        [("Mobilfunk, 14 Anschlüsse", "14", "19.95"), ("Festnetz und Internet Büro", "1", "89.00")],
    ),
    Sample(
        "sanitaer",
        "Q-55128",
        2,
        30,
        S.REVIEW,
        [("Waschtisch-Armatur", "18", "112.50"), ("Siphon verchromt", "18", "21.80")],
        ("2", 14),
    ),
    # In Freigabe
    Sample(
        "rohr",
        "EW-88107",
        7,
        30,
        S.IN_APPROVAL,
        [
            ("Rohrschellen-Sortiment", "25", "46.20"),
            ("Verbundrohr 16 mm, Rolle 100 m", "9", "133.73"),
        ],
        ("3", 10),
    ),
    Sample(
        "sanitaer",
        "Q-55041",
        9,
        30,
        S.IN_APPROVAL,
        [("Wärmepumpe Luft/Wasser 9 kW", "1", "6890.00"), ("Pufferspeicher 300 l", "1", "1240.00")],
        ("2", 10),
    ),
    Sample(
        "auto",
        "AR-30418",
        4,
        14,
        S.IN_APPROVAL,
        [("Inspektion Transporter", "1", "418.00"), ("Bremsbeläge vorn", "1", "164.50")],
    ),
    Sample(
        "software",
        "DS-2047",
        5,
        14,
        S.IN_APPROVAL,
        [("Lizenz Einsatzplanung, 25 Plätze", "25", "29.00")],
    ),
    Sample(
        "reinigung",
        "BF-0912",
        6,
        14,
        S.IN_APPROVAL,
        [("Büroreinigung, Monatspauschale", "1", "385.00")],
    ),
    Sample("werkzeug", "HT-2244", 19, 14, S.IN_APPROVAL, [("Presszange Akku", "1", "1149.00")]),
    # Rückfrage
    Sample(
        "auto",
        "AR-30377",
        12,
        14,
        S.QUERY,
        [("Reifenwechsel, 4 Fahrzeuge", "4", "69.00"), ("Einlagerung Reifen", "4", "45.00")],
        note="Wir haben nur drei Fahrzeuge abgegeben. Bitte beim Autohaus nachfragen.",
    ),
    Sample(
        "sanitaer",
        "Q-54980",
        14,
        30,
        S.QUERY,
        [("Duschrinne Edelstahl 900 mm", "6", "148.00")],
        note="Für welche Baustelle war die Lieferung?",
    ),
    # Freigegeben
    Sample("strom", "TS-771204", 8, 14, S.APPROVED, [("Strom Betriebsgebäude", "2840", "0.31")]),
    Sample("miete", "L-12", 10, 14, S.APPROVED, [("Miete Lagerhalle", "1", "1850.00")]),
    Sample("papier", "QB-40388", 11, 14, S.APPROVED, [("Toner schwarz", "4", "78.50")]),
    Sample("tank", "TN-11790", 8, 10, S.APPROVED, [("Diesel, Sammelrechnung", "388", "1.37")]),
    Sample("rohr", "EW-87960", 16, 30, S.APPROVED, [("Dämmschalen 22 mm", "140", "3.85")]),
    Sample(
        "versicherung",
        "NA-55-1803",
        9,
        30,
        S.APPROVED,
        [("Betriebshaftpflicht, Quartal", "1", "742.00")],
        tax_rate=Decimal(0),
    ),
    # Exportiert
    Sample("strom", "TS-768811", 38, 14, S.EXPORTED, [("Strom Betriebsgebäude", "2710", "0.31")]),
    Sample("miete", "L-11", 40, 14, S.EXPORTED, [("Miete Lagerhalle", "1", "1850.00")]),
    Sample(
        "reinigung",
        "BF-0871",
        36,
        14,
        S.EXPORTED,
        [("Büroreinigung, Monatspauschale", "1", "385.00")],
    ),
    Sample(
        "telefon",
        "FN-894420",
        33,
        14,
        S.EXPORTED,
        [("Mobilfunk, 14 Anschlüsse", "14", "19.95"), ("Festnetz und Internet Büro", "1", "89.00")],
    ),
    Sample(
        "sanitaer",
        "Q-54417",
        35,
        30,
        S.EXPORTED,
        [("Heizkörper Typ 22", "12", "189.00")],
        ("2", 10),
    ),
    Sample(
        "software",
        "DS-1988",
        35,
        14,
        S.EXPORTED,
        [("Lizenz Einsatzplanung, 25 Plätze", "25", "29.00")],
    ),
    Sample("papier", "QB-40102", 42, 14, S.EXPORTED, [("Briefumschläge, Karton", "2", "32.80")]),
    Sample("tank", "TN-11655", 39, 10, S.EXPORTED, [("Diesel, Sammelrechnung", "401", "1.41")]),
    Sample("werkzeug", "HT-2175", 44, 14, S.EXPORTED, [("Trennscheiben, 50 Stück", "3", "54.00")]),
    # Abgelehnt
    Sample(
        "telefon",
        "FN-897002",
        21,
        14,
        S.REJECTED,
        [("Einrichtung Zusatzpaket", "1", "249.00")],
        note="Das Zusatzpaket wurde nie bestellt.",
    ),
]


# Diese freigegebene Rechnung kommt in der Demo als Dublette noch einmal.
DUPLICATE_OF = "TS-771204"


@dataclass(frozen=True)
class SampleFile:
    supplier: str
    number: str
    days_ago: int
    payment_days: int
    lines: list[tuple[str, str, str]]
    discount: tuple[str, int] | None
    einvoice: bool


# Vorbereitete Rechnungen zum Ausprobieren. Die Dublette entsteht aus DUPLICATE_OF.
SAMPLE_FILES = {
    "einvoice": SampleFile(
        "rohr",
        "EW-88241",
        1,
        30,
        [("Kupferrohr 15 mm, Stange 5 m", "40", "21.80"), ("Kugelhahn 3/4 Zoll", "24", "14.35")],
        ("3", 10),
        einvoice=True,
    ),
    "discount": SampleFile(
        "sanitaer",
        "Q-55203",
        6,
        30,
        [("Wand-WC, Komplettset", "4", "389.00"), ("Unterputz-Spülkasten", "4", "214.50")],
        ("3", 10),
        einvoice=False,
    ),
    "fraud": SampleFile(
        "software",
        "DS-2068",
        0,
        14,
        [("Lizenz Einsatzplanung, 25 Plätze", "25", "29.00"), ("Zusatzmodul Zeiterfassung", "1", "180.00")],
        None,
        einvoice=True,
    ),
}
