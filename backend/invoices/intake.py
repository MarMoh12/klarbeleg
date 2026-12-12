"""Eingang von Dateien: Inhalt prüfen, sicher ablegen, Rechnung anlegen."""

import hashlib
import shutil
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from audit.models import AuditAction, build_entry
from invoices.einvoice import is_einvoice_xml
from invoices.models import Document, DocumentKind, Invoice, InvoiceChannel, InvoiceStatus
from workspaces.models import User, Workspace

MAX_PAGES = 30
MAX_IMAGE_PIXELS = 40_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
PAGE_SCALE = 2


class UploadRejected(Exception):
    """Die Datei wird nicht angenommen. Die Meldung sagt, warum und was zu tun ist."""


@dataclass
class Inspected:
    kind: DocumentKind
    content_type: str
    extension: str
    page_sizes: list[list[float]]


def inspect(content: bytes) -> Inspected:
    """Bestimmt die Dateiart am Inhalt, nicht an der Endung, und prüft, ob sie lesbar ist."""
    if len(content) > settings.MAX_UPLOAD_BYTES:
        megabytes = settings.MAX_UPLOAD_BYTES // 1_000_000
        raise UploadRejected(f"Die Datei ist größer als {megabytes} MB.")
    if content.startswith(b"%PDF-"):
        return _inspect_pdf(content)
    if content.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        return _inspect_image(content)
    if content.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<") and is_einvoice_xml(content):
        return Inspected(DocumentKind.XML, "application/xml", "xml", [])
    raise UploadRejected(
        "Diese Datei können wir nicht lesen. Möglich sind PDF, E-Rechnungen als XML sowie Fotos "
        "als JPG oder PNG."
    )


def _inspect_pdf(content: bytes) -> Inspected:
    try:
        document = pdfium.PdfDocument(content)
    except pdfium.PdfiumError as error:
        raise UploadRejected(
            "Das PDF ist beschädigt oder mit einem Passwort geschützt. Bitte laden Sie eine "
            "ungeschützte Fassung hoch."
        ) from error
    try:
        if len(document) == 0 or len(document) > MAX_PAGES:
            raise UploadRejected(f"Das PDF darf höchstens {MAX_PAGES} Seiten haben.")
        sizes = [list(document[index].get_size()) for index in range(len(document))]
    finally:
        document.close()
    return Inspected(DocumentKind.PDF, "application/pdf", "pdf", sizes)


def _inspect_image(content: bytes) -> Inspected:
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
        with Image.open(BytesIO(content)) as image:
            upright = ImageOps.exif_transpose(image)
            size = [float(upright.width), float(upright.height)]
            image_format = image.format
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise UploadRejected("Das Foto lässt sich nicht öffnen. Bitte versuchen Sie es erneut.") from error
    extension = "png" if image_format == "PNG" else "jpg"
    return Inspected(
        DocumentKind.IMAGE, f"image/{'png' if extension == 'png' else 'jpeg'}", extension, [size]
    )


def workspace_dir(workspace_id: object) -> Path:
    return Path(settings.FILES_ROOT) / str(workspace_id)


def document_dir(document: Document) -> Path:
    return workspace_dir(document.workspace_id) / str(document.id)


@transaction.atomic
def receive(
    *,
    workspace: Workspace,
    user: User,
    filename: str,
    content: bytes,
    channel: InvoiceChannel = InvoiceChannel.UPLOAD,
) -> Invoice:
    """Legt eine Rechnung im Status Eingegangen an. Das Auslesen folgt im Hintergrund."""
    inspected = inspect(content)
    now = timezone.now()
    invoice = Invoice.objects.create(
        workspace=workspace,
        captured_by=user,
        status=InvoiceStatus.RECEIVED,
        channel=channel,
        received_at=now,
    )
    document = Document(
        workspace=workspace,
        invoice=invoice,
        kind=inspected.kind,
        content_type=inspected.content_type,
        filename=Path(filename).name[:200] or f"rechnung.{inspected.extension}",
        size=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        page_sizes=inspected.page_sizes,
    )
    document.original_name = f"original.{inspected.extension}"
    store(document, document.original_name, content)
    document.save()
    build_entry(invoice=invoice, action=AuditAction.RECEIVED, actor=user, created_at=now).save()
    return invoice


def store(document: Document, name: str, content: bytes) -> None:
    folder = document_dir(document)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)


def words_for(document: Document) -> list[Any] | None:
    """Textebene des angezeigten PDFs. Wird beim ersten Bedarf ermittelt und gespeichert."""
    if document.display_kind != DocumentKind.PDF or not document.display_name:
        return None
    if document.text_layer is None:
        ensure_original(document)
        from invoices.textlayer import extract_words

        document.text_layer = extract_words((document_dir(document) / document.display_name).read_bytes())
        document.save(update_fields=["text_layer"])
    return document.text_layer


def remove_workspace_files(workspace_id: object) -> None:
    shutil.rmtree(workspace_dir(workspace_id), ignore_errors=True)


def ensure_original(document: Document) -> Path:
    """Pfad der Originaldatei. Belege der Beispieldaten entstehen erst beim ersten Bedarf."""
    path = document_dir(document) / document.original_name
    if path.exists():
        return path
    if document.invoice.channel != InvoiceChannel.SEED:
        raise FileNotFoundError(path)
    from demo.documents import seed_file

    content = seed_file(document.invoice)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
    document.size = len(content)
    document.sha256 = hashlib.sha256(content).hexdigest()
    document.save(update_fields=["size", "sha256"])
    return path


def render_page(document: Document, number: int) -> Path:
    """Seite als Bild. Wird beim ersten Abruf erzeugt und danach wiederverwendet."""
    ensure_original(document)
    target = document_dir(document) / f"page-{number}.webp"
    if target.exists():
        return target
    source = document_dir(document) / document.display_name
    if document.display_kind == DocumentKind.IMAGE:
        with Image.open(source) as image:
            page = ImageOps.exif_transpose(image).convert("RGB")
            page.thumbnail((2000, 2000))
    else:
        pdf = pdfium.PdfDocument(source)
        try:
            page = pdf[number - 1].render(scale=PAGE_SCALE).to_pil().convert("RGB")
        finally:
            pdf.close()
    temporary = target.with_suffix(".tmp")
    page.save(temporary, "WEBP", quality=82)
    temporary.replace(target)
    return target
