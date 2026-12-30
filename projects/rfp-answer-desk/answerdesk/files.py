"""Read RFP files and write the two export files."""

import io
import re
from datetime import date

import docx
import openpyxl
from docx.shared import Pt, RGBColor
from openpyxl.styles import Alignment, Font, PatternFill
from pypdf import PdfReader

from .extract import KINDS

LEVELS = {"match": "Match", "check": "Check", "gap": "Possible gap"}
STATUSES = {"open": "Open", "draft": "Draft", "approved": "Approved"}


class FileError(Exception):
    """A problem the user should read."""


def read_upload(name, data):
    ending = name.lower().rsplit(".", 1)[-1]
    try:
        if ending in ("txt", "md"):
            text = data.decode("utf-8-sig", errors="replace")
        elif ending == "docx":
            text = _read_docx(data)
        elif ending == "pdf":
            text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        else:
            raise FileError("Use a .docx, .pdf, .txt or .md file.")
    except FileError:
        raise
    except Exception as error:  # the file libraries raise many different errors for broken files
        raise FileError("This file could not be read. It may be damaged or locked with a password.") from error
    if not text.strip():
        raise FileError("No text was found. If this is a scanned PDF, run text recognition (OCR) on it first.")
    return text


def _read_docx(data):
    lines = []
    for part in docx.Document(io.BytesIO(data)).iter_inner_content():
        if hasattr(part, "rows"):
            for row in part.rows:
                cells = list(dict.fromkeys(cell.text.strip() for cell in row.cells))
                lines += [line for cell in cells for line in cell.splitlines()]
        else:
            heading = part.style is not None and part.style.name.startswith(("Heading", "Title"))
            lines.append(("# " if heading and part.text.strip() else "") + part.text)
    return "\n".join(lines)


def _xml_safe(text):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text or ""))


def matrix_xlsx(bid, items, titles):
    """The compliance matrix: one row for each requirement."""
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Compliance matrix"
    head = ["No.", "Section", "Requirement", "Type", "Match", "Library entry", "Answer", "Status", "Owner"]
    sheet.append(head)
    for row, item in enumerate(items, 2):
        values = [item["position"], item["section"], item["text"], KINDS[item["kind"]], LEVELS[item["level"]],
                  titles.get(item["entry_id"], ""), item["answer"], STATUSES[item["status"]], item["owner"]]
        for column, value in enumerate(values, 1):
            cell = sheet.cell(row, column)
            cell.value = value if column == 1 else _xml_safe(value)
            if column > 1:
                cell.data_type = "s"  # client text such as "=1+1" must never run as a formula
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A4D")
    for letter, width in zip("ABCDEFGHI", (6, 24, 58, 12, 13, 28, 58, 11, 16)):
        sheet.column_dimensions[letter].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    return _bytes(book)


def response_docx(bid, items):
    """The response document. Only approved answers are printed."""
    document = docx.Document()
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(11)
    document.add_heading(_xml_safe(f"Response: {bid['title']}"), 0)
    document.add_paragraph(_xml_safe(f"Prepared for {bid['client'] or 'the client'} on {date.today():%d %B %Y}"))
    waiting = sum(item["status"] != "approved" for item in items)
    if waiting:
        _red(document.add_paragraph(), f"DRAFT. {waiting} of {len(items)} answers are not approved yet.")
    section = None
    for item in items:
        if item["section"] != section:
            section = item["section"]
            document.add_heading(_xml_safe(section or "Requirements"), 1)
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.keep_with_next = True
        paragraph.add_run(_xml_safe(f"{item['position']}. {item['text']}")).bold = True
        if item["status"] == "approved":
            document.add_paragraph(_xml_safe(item["answer"]))
        else:
            _red(document.add_paragraph(), "[Answer not approved yet]")
    return _bytes(document)


def _red(paragraph, text):
    run = paragraph.add_run(text)
    run.bold, run.font.color.rgb = True, RGBColor(0xA6, 0x2B, 0x1F)


def _bytes(file):
    buffer = io.BytesIO()
    file.save(buffer)
    buffer.seek(0)
    return buffer
