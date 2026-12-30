"""Read an order export (CSV or Excel) from any POS or delivery app."""

import csv
import hashlib
import hmac
import io
import re
from datetime import date, datetime

import openpyxl

FIELDS = {  # field: (label, needed, words that often appear in the column name)
    "order": ("Order or invoice number", True, ["order id", "order no", "invoice", "bill no", "order", "memo", "receipt"]),
    "when": ("Date (and time)", True, ["date", "created", "time", "তারিখ"]),
    "item": ("Item", True, ["item", "product", "dish", "menu", "food", "পণ্য"]),
    "amount": ("Line total", True, ["line total", "amount", "subtotal", "total", "sales", "price", "টাকা"]),
    "quantity": ("Quantity", False, ["qty", "quantity", "পরিমাণ"]),
    "customer": ("Customer phone or code", False, ["phone", "mobile", "customer", "ফোন"]),
    "status": ("Order status", False, ["status", "state"]),
}
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y",
                "%d %b %Y", "%d-%b-%Y", "%d %B %Y", "%b %d, %Y", "%m/%d/%Y", "%Y/%m/%d"]
TIME_FORMATS = ["", " %H:%M", " %H:%M:%S", " %I:%M %p", " %I:%M:%S %p"]
CANCELLED = re.compile(r"cancel|refund|return|void|reject|fail|বাতিল", re.I)
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MAX_ROWS = 300_000


class ImportProblem(Exception):
    """A problem the user should read."""


def read_table(name, data):
    """Return (column names, rows). Skips title lines above the column names."""
    ending = name.lower().rsplit(".", 1)[-1]
    if ending == "csv":
        rows = _read_csv(data)
    elif ending == "xlsx":
        try:
            book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            rows = [list(row) for row in book.active.iter_rows(values_only=True, max_row=MAX_ROWS)]
        except Exception as error:  # openpyxl raises many different errors for broken files
            raise ImportProblem("This Excel file could not be read. Try to save it again as .xlsx or .csv.") from error
    else:
        raise ImportProblem("Use a .csv or .xlsx file. Save an old .xls file as .xlsx first.")
    rows = [row for row in rows if any(cell not in (None, "") for cell in row)]
    if len(rows) < 2:
        raise ImportProblem("The file has no rows.")

    def known_names(row):
        return sum(any(word in str(cell).lower() for _, _, words in FIELDS.values() for word in words)
                   for cell in row if isinstance(cell, str))
    top = max(range(min(15, len(rows) - 1)), key=lambda i: (known_names(rows[i]), -i))
    header = [str(cell).strip() if cell not in (None, "") else f"Column {n}" for n, cell in enumerate(rows[top], 1)]
    return header, [(row + [None] * len(header))[:len(header)] for row in rows[top + 1:]]


def _read_csv(data):
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeError:
            continue
    else:
        raise ImportProblem("The text in this file could not be read. Save it as CSV UTF-8.")
    first = "\n".join(text.splitlines()[:20])
    separator = max(",;\t|", key=first.count)
    return [row for _, row in zip(range(MAX_ROWS), csv.reader(io.StringIO(text), delimiter=separator))]


def guess_columns(header):
    """Suggest a column number for each field. The user can change it."""
    guess, names = {}, [name.lower().replace("_", " ") for name in header]
    for field, (_, _, words) in FIELDS.items():
        for word in words:
            found = next((i for i, name in enumerate(names) if word in name and i not in guess.values()), None)
            if found is not None:
                guess[field] = found
                break
    return guess


def find_date_format(values):
    """Find one format that fits all dates. Day comes before month if both fit."""
    texts = [str(v).translate(DIGITS).strip().replace("T", " ") for v in values if isinstance(v, str) and v.strip()][:3000]
    if not texts:
        return None
    best, best_count = None, 0
    for day_format in DATE_FORMATS:
        for time_format in TIME_FORMATS:
            count = sum(_parse(text, day_format + time_format) is not None for text in texts)
            if count > best_count:
                best, best_count = day_format + time_format, count
    if best_count < 0.9 * len(texts):
        raise ImportProblem(f"The dates could not be read, for example '{texts[0]}'. Use a form such as 31/12/2026.")
    return best


def _parse(text, date_format):
    try:
        return datetime.strptime(text, date_format)
    except ValueError:
        return None


def to_number(value):
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"[^\d.\-]", "", re.sub(r"(?i)tk\.?|bdt|৳|,", "", str(value or "").translate(DIGITS)))
    try:
        return float(text)
    except ValueError:
        return None


def hide_customer(value, salt):
    """Turn a phone number into a code that cannot be read back without the salt."""
    text = str(int(value)) if isinstance(value, float) else str(value or "")
    text = text.translate(DIGITS).strip().lower()
    digits = re.sub(r"\D", "", text)
    if len(digits) >= 10 and not re.search(r"[a-z]", text):
        text = digits[-10:]  # +880 1711..., 01711... and 1711... are the same person
    return hmac.new(salt, text.encode(), hashlib.sha256).hexdigest()[:16] if text else ""


def read_lines(rows, columns, salt):
    """Return (order lines, report). Bad rows are counted and shown, never guessed."""
    missing = [FIELDS[f][0] for f in FIELDS if FIELDS[f][1] and f not in columns]
    if missing:
        raise ImportProblem("Choose a column for: " + ", ".join(missing) + ".")
    if len(set(columns.values())) < len(columns):
        raise ImportProblem("Two fields use the same column.")
    date_format = find_date_format([row[columns["when"]] for row in rows])
    lines, bad, cancelled = [], [], 0
    for number, row in enumerate(rows, 1):
        cell = {field: row[index] for field, index in columns.items()}
        if cell.get("status") and CANCELLED.search(str(cell["status"])):
            cancelled += 1
            continue
        when = cell["when"]
        if isinstance(when, str) and date_format:
            when = _parse(when.translate(DIGITS).strip().replace("T", " "), date_format)
        elif isinstance(when, date) and not isinstance(when, datetime):
            when = datetime(when.year, when.month, when.day)
        amount, item = to_number(cell["amount"]), str(cell["item"] or "").strip()
        order = cell["order"]
        order = str(int(order)) if isinstance(order, float) and order.is_integer() else str(order or "").strip()
        problem = ("no order number" if not order else "date not readable" if not isinstance(when, datetime) else
                   "date is in the future" if when.date() > date.today() else
                   "no item name" if not item else "amount not readable" if amount is None else
                   "amount is negative" if amount < 0 else None)
        if problem:
            bad.append((number, problem))
            continue
        quantity = to_number(cell.get("quantity")) if cell.get("quantity") not in (None, "") else 1
        lines.append({"order_no": order, "day": when.date().isoformat(), "hour": when.hour, "item": item[:120],
                      "quantity": quantity or 1, "amount": amount,
                      "customer": hide_customer(cell.get("customer"), salt)})
    has_time = date_format is None or "%H" in date_format or "%I" in date_format
    if not has_time or not any(line["hour"] for line in lines):
        for line in lines:
            line["hour"] = None
    return lines, {"bad": bad, "cancelled": cancelled,
                   "date_format": "" if date_format is None else date(2026, 12, 31).strftime(date_format.split(" %H")[0].split(" %I")[0])}
