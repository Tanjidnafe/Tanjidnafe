# Campaign Proof

A marketing agency tells a restaurant "your video worked". Did it? Sales go up
and down on their own, and Friday always beats Monday. This local web app reads
the shop's orders, measures whether a campaign really raised sales, and makes a
report for the client in Bangla or English.

![Report in Bangla with invented sample data](docs/report-bangla.png)

## What it does

- Imports orders from a CSV or Excel export. You choose which column is which,
  so it is not tied to one POS or delivery app.
- Measures a campaign for the whole shop or for one item, and checks whether
  the other items lost sales at the same time.
- Says **clearly higher**, **clearly lower**, **no clear change** or **too little
  history**, with a likely range and the money left after the campaign cost.
- Shows top items, busy hours, regular customers who stopped, and items that
  are bought together.
- Prints a report, or saves it as PDF from the browser.

Phone numbers are turned into codes before they are saved. Everything stays on
your computer, in one SQLite file (`instance/campaignproof.db`). Never upload
that file or a client's order export to GitHub.

<details><summary>More screenshots</summary>

![Client page](docs/client.png)
![Report in English](docs/report-english.png)

</details>

## Run it in VS Code

You need Python 3.10 or newer (tested on 3.13, Linux) and the VS Code Python extension.

1. In VS Code choose **File > Open Folder** and open this folder, `campaign-proof`.
2. Open **Terminal > New Terminal** and run the commands for your system.

   Windows (PowerShell):

   ```powershell
   py -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python app.py
   ```

   Mac or Linux:

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   .venv/bin/python app.py
   ```

3. Open <http://127.0.0.1:5001> and click **Load sample data**.
4. Stop the app with `Ctrl+C`.

To start with F5 instead: press `Ctrl+Shift+P`, choose **Python: Select
Interpreter**, pick the one in `.venv`, then press F5.

Tests and evaluation (on Windows use `.venv\Scripts\python`):

```bash
.venv/bin/python -m pytest
.venv/bin/python evaluation/evaluate.py
```

## Use it for a real client

1. Ask for an order export with one row for each item: order number, date, item
   and line total. Customer phone, quantity and status are optional.
2. Get at least 10 weeks from before the campaign. More is better.
3. Ask for the gross margin. The profit figures are only as good as this number.
4. Enter the campaign dates before you look at the sales. Choosing dates
   afterwards to fit a good week makes the result worthless.

## How it measures

1. **Expected sales:** each campaign day is compared with the same weekday in
   the four weeks before.
2. **Practice runs:** the same calculation is repeated for every earlier period
   of the same length. Nothing special happened then, so this shows how far
   sales move on their own. Days of other campaigns are left out.
3. **Growth:** the usual practice result is taken out, so a growing shop does
   not make every campaign look good.
4. **Verdict:** a result is clear only if it lies outside about 94% of the practice runs.

The code is in `campaignproof/measure.py`, in plain Python. It is statistics,
not a language model.

| File | Job |
|---|---|
| `campaignproof/importer.py` | Reads and checks order files |
| `campaignproof/measure.py` | Measures the campaign |
| `campaignproof/insights.py` | Items, hours, customers and ideas |
| `campaignproof/words.py` | Report text in English and Bangla |
| `campaignproof/charts.py` | Charts as SVG |
| `campaignproof/store.py`, `web.py` | Saved data (SQLite) and pages (Flask) |

## Measured result

500 **simulated** shops in each row, where the true effect is known. This is
the case with 120 days of history and a 7-day campaign:

| True effect | "10% above last week" says it worked | This app says "clearly higher" | Likely range holds the truth |
|---|---|---|---|
| none | 19% (wrong) | 5% (wrong) | 91% |
| +15% | 73% | 56% | 88% |
| +30% | 95% | 89% | 86% |
| +50% | 99% | 99% | 89% |

The app makes fewer false claims, but it also misses more small effects. With a
14-day campaign and 120 days of history it was wrong more often: with no true
effect it said "higher" in 7% and "lower" in 9% of the shops. `evaluate.py`
prints all cases. The cut-off was chosen with another random seed. Real shops
are messier than simulated ones, so expect more errors.

## Limits

- It cannot separate a campaign from a holiday, the weather, a price change or
  a competitor in the same days. Eid and Ramadan need special care.
- Small shops and rarely sold items vary a lot. "No clear change" does not
  prove that a campaign failed.
- It has not been tested with an export from a real POS or delivery app.
- It counts sales on the campaign days only, not customers who come back later.
- An order after midnight counts for the new day.
- The app shows how many regulars stopped, not who they are, because phone
  numbers are not saved.
- One user, no login. It accepts connections from this computer only and uses
  Flask's development server.
- Not tested on Windows or Mac. Have a native reader check the Bangla text.

## Sample data

`data/sample_orders.csv` is invented and made by `data/make_sample.py`. In it,
Kacchi Biryani orders were raised by about 45% for ten days. The app reports
+61%, with a likely range of about +15% to +103%. This shows why the range
matters more than the single number.

Built with AI assistance (Claude).
