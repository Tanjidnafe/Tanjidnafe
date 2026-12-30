import io
from datetime import datetime

import openpyxl
import pytest

from campaignproof.importer import (ImportProblem, find_date_format, guess_columns, hide_customer, read_lines, read_table,
                                    to_number)

CSV = """My Shop,,,,,
Invoice No,Date,Mobile,Product Name,Qty,Amount,Status
1,13/12/2026 19:30,01711-000001,Tea,2,"1,240",Paid
2,14/12/2026 20:00,+880 1711 000001,Tea,1,৳20,Cancelled
3,not a date,,Tea,1,20,Paid
4,03/12/2026 21:00,8801711000001,Cake,1,Tk. 50,Paid
""".encode()


def test_csv_with_title_line_money_signs_and_bad_rows():
    header, rows = read_table("export.csv", CSV)
    columns = guess_columns(header)
    assert header[columns["order"]] == "Invoice No" and header[columns["item"]] == "Product Name"
    with pytest.raises(ImportProblem):  # one bad date in four is too many to trust the format
        read_lines(rows, columns, b"salt")
    lines, report = read_lines(rows[:2] + rows[3:] * 9 + rows[2:3], columns, b"salt")
    assert (lines[0]["amount"], lines[0]["hour"], lines[1]["day"]) == (1240, 19, "2026-12-03")
    assert report["cancelled"] == 1 and report["bad"] == [(12, "date not readable")]


def test_excel_with_real_dates():
    book = openpyxl.Workbook()
    book.active.append(["Order ID", "Order Date", "Item", "Total"])
    book.active.append([7, datetime(2026, 5, 2, 13), "Rice", 90.5])
    file = io.BytesIO()
    book.save(file)
    header, rows = read_table("a.xlsx", file.getvalue())
    lines, _ = read_lines(rows, guess_columns(header), b"salt")
    assert (lines[0]["order_no"], lines[0]["day"], lines[0]["hour"], lines[0]["amount"]) == ("7", "2026-05-02", 13, 90.5)


def test_date_format_and_bangla_digits():
    assert find_date_format(["03/04/2026", "05/04/2026"]) == "%d/%m/%Y"
    assert find_date_format(["12/31/2026", "12/30/2026"]) == "%m/%d/%Y"
    assert find_date_format(["৩১/১২/২০২৬"]) == "%d/%m/%Y"
    assert to_number("৳১,২৫০") == 1250


def test_phone_is_hidden_and_spellings_match():
    code = hide_customer("01711-000001", b"salt")
    assert "1711" not in code
    assert code == hide_customer("+880 1711 000001", b"salt") == hide_customer(8801711000001.0, b"salt")
    assert code != hide_customer("01711-000001", b"other salt")


def test_wrong_files_get_a_clear_message():
    for name, data in (("a.pdf", b"x"), ("a.xlsx", b"x"), ("a.csv", b"only one line")):
        with pytest.raises(ImportProblem):
            read_table(name, data)
