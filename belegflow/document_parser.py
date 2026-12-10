from io import BytesIO
from pathlib import Path
from threading import RLock
from zipfile import ZipFile

import pypdfium2 as pdfium  # type: ignore[import-untyped]
from defusedxml.ElementTree import fromstring
from docx import Document
from openpyxl import load_workbook
from PIL import Image, ImageOps, ImageSequence

from .ollama_client import ocr_image

MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 100
MAX_PIXELS = 20_000_000
MAX_TEXT = 1_000_000
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
PDF_LOCK = RLock()

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


def image_to_text(image):
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image too large")

    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")
    image.thumbnail((2200, 2200))

    buffer = BytesIO()
    image.save(buffer, format="PNG")

    return ocr_image(buffer.getvalue())


def parse_image(data):
    with Image.open(BytesIO(data)) as image:
        frame_count = getattr(image, "n_frames", 1)
        if (
            not isinstance(frame_count, int)
            or frame_count < 1
            or frame_count > MAX_PAGES
        ):
            raise ValueError("Too many image pages")

        texts = []

        for index, page in enumerate(ImageSequence.Iterator(image)):
            if index >= MAX_PAGES:
                raise ValueError("Too many image pages")
            texts.append(image_to_text(page))

    return "\n\n".join(texts)


def parse_pdf(data):
    with PDF_LOCK:
        document = pdfium.PdfDocument(data)

        try:
            if len(document) > MAX_PAGES:
                raise ValueError("Too many PDF pages")

            texts = []

            for index in range(len(document)):
                page = document[index]

                try:
                    textpage = page.get_textpage()

                    try:
                        text = textpage.get_text_bounded().strip()
                    finally:
                        textpage.close()

                    if not text:
                        width, height = page.get_size()

                        if width <= 0 or height <= 0:
                            raise ValueError("Invalid page size")

                        scale = min(2.5, 2200 / max(width, height))

                        bitmap = page.render(scale=scale)

                        try:
                            text = image_to_text(bitmap.to_pil())
                        finally:
                            bitmap.close()

                    texts.append(f"[Page {index + 1}]\n{text}")

                finally:
                    page.close()

            return "\n\n".join(texts)

        finally:
            document.close()


def validate_office_archive(data):
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()

        if len(entries) > 5000:
            raise ValueError("Too many archive entries")

        total = sum(entry.file_size for entry in entries)

        if total > MAX_ARCHIVE_BYTES:
            raise ValueError("Office archive too large")

        for entry in entries:
            if entry.flag_bits & 1:
                raise ValueError("Encrypted archive unsupported")

            if entry.filename.lower().endswith("vbaproject.bin"):
                raise ValueError("Macros unsupported")

        return {entry.filename for entry in entries}


def parse_docx(data):
    validate_office_archive(data)
    document = Document(BytesIO(data))

    lines = [p.text for p in document.paragraphs]

    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(lines)


def parse_xlsx(data):
    validate_office_archive(data)

    book = load_workbook(
        BytesIO(data),
        read_only=True,
        data_only=True,
        keep_links=False,
    )

    try:
        lines = []
        total_cells = 0

        for sheet in book.worksheets:
            lines.append(f"[Sheet: {sheet.title}]")

            for row in sheet.iter_rows(
                max_row=min(sheet.max_row or 10000, 10000),
                max_col=min(sheet.max_column or 100, 100),
                values_only=True,
            ):
                total_cells += len(row)

                if total_cells > 200000:
                    raise ValueError("Workbook too large")

                lines.append(
                    " | ".join(str(value) if value is not None else "" for value in row)
                )

        return "\n".join(lines)

    finally:
        book.close()


def parse_xml(data):
    root = fromstring(
        data,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )

    lines = []

    for element in root.iter():
        if element.text and element.text.strip():
            name = element.tag.rsplit("}", 1)[-1]
            lines.append(f"{name}: {element.text.strip()}")

    return "\n".join(lines)


_PARSERS = {
    ".pdf": parse_pdf,
    ".png": parse_image,
    ".jpg": parse_image,
    ".jpeg": parse_image,
    ".tiff": parse_image,
    ".tif": parse_image,
    ".webp": parse_image,
    ".docx": parse_docx,
    ".xlsx": parse_xlsx,
    ".xml": parse_xml,
    ".txt": lambda value: value.decode("utf-8-sig"),
    ".csv": lambda value: value.decode("utf-8-sig"),
}
SUPPORTED_EXTENSIONS = frozenset(_PARSERS)


def extract_text(filename, data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Invalid document size")

    extension = Path(filename).suffix.lower()

    parser = _PARSERS.get(extension)

    if parser is None:
        raise ValueError("Unsupported document format")

    text = parser(data).strip()

    if not text:
        raise ValueError("No readable document text")

    if len(text) > MAX_TEXT:
        raise ValueError("Extracted text exceeds limit")

    return text
