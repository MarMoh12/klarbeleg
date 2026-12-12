"""Fundstellen von Werten im Dokument, bestimmt über die Textebene des PDFs.

Wird ein Wert nicht gefunden, gibt es keine Fundstelle. Geraten wird nichts.
"""

from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import TypedDict

import pdfplumber

from invoices.rendering import de_amount

MAX_PAGES = 10
MAX_WORDS_PER_MATCH = 8


class Word(TypedDict):
    page: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float


class Box(TypedDict):
    page: int
    x: float
    y: float
    width: float
    height: float


def extract_words(pdf: bytes) -> list[Word]:
    """Alle Wörter mit Position, relativ zur Seitengröße (0 bis 1)."""
    words: list[Word] = []
    with pdfplumber.open(BytesIO(pdf)) as document:
        for number, page in enumerate(document.pages[:MAX_PAGES], start=1):
            for word in page.extract_words():
                words.append(
                    Word(
                        page=number,
                        text=word["text"],
                        x0=round(word["x0"] / page.width, 4),
                        y0=round(word["top"] / page.height, 4),
                        x1=round(word["x1"] / page.width, 4),
                        y1=round(word["bottom"] / page.height, 4),
                    )
                )
    return words


def _normalize(text: str) -> str:
    return "".join(text.split()).casefold().removesuffix("€").removesuffix("eur")


def candidates(value: object) -> list[str]:
    """So kann ein Wert im Dokument geschrieben stehen."""
    if value is None or value == "":
        return []
    if isinstance(value, date):
        return [value.strftime("%d.%m.%Y"), value.strftime("%d.%m.%y"), value.isoformat()]
    if isinstance(value, Decimal):
        german = de_amount(value)
        return [german, german.replace(".", ""), f"{value:.2f}"]
    return [str(value)]


def locate(words: list[Word], value: object, *, last: bool = False) -> Box | None:
    """Fundstelle eines Werts. Mit `last` zählt der letzte Treffer, etwa für die Gesamtsumme."""
    targets = {_normalize(text) for text in candidates(value)} - {""}
    if not targets:
        return None
    found: list[Box] = []
    for start in range(len(words)):
        joined = ""
        for end in range(start, min(start + MAX_WORDS_PER_MATCH, len(words))):
            if words[end]["page"] != words[start]["page"]:
                break
            joined += _normalize(words[end]["text"])
            if joined in targets:
                found.append(_box(words[start : end + 1]))
                break
            if not any(target.startswith(joined) for target in targets):
                break
    if not found:
        return None
    return found[-1] if last else found[0]


def _box(words: list[Word]) -> Box:
    x0 = min(word["x0"] for word in words)
    y0 = min(word["y0"] for word in words)
    return Box(
        page=words[0]["page"],
        x=x0,
        y=y0,
        width=round(max(word["x1"] for word in words) - x0, 4),
        height=round(max(word["y1"] for word in words) - y0, 4),
    )
