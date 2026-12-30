# RFP Answer Desk

A client sends a long request for proposal (RFP). Someone must find every
requirement, look for the company's past answers, and notice what the company
cannot do. This local web app does the first pass, and a person makes every decision.

![Review screen: the client asks for 24 hours, the saved answer says 48](docs/review.png)

## What it does

- Reads an RFP from Word, PDF or pasted text and lists its requirements as
  mandatory, wanted or question.
- Finds the closest entries in your answer library and shows why (score and shared words).
- Marks requirements without a close match as **possible gaps**.
- Compares numbers. If the client wants 24 hours and your answer says 48, you
  must confirm that you compared them before you can approve the answer.
- Learns: an approved answer adds the client's wording to the library entry.
- Exports a compliance matrix (Excel) and a response (Word). Only approved
  answers are printed in the Word file.
- Optional: rewords an answer with a local AI model. The app works without it.

Everything stays on your computer, in one SQLite file (`instance/answerdesk.db`).

| A possible gap | The answer library |
|---|---|
| ![A requirement with no close match](docs/gap.png) | ![Answer library](docs/library.png) |

## Run it in VS Code

You need Python 3.10 or newer (tested on 3.13, Linux) and the VS Code Python extension.

1. In VS Code choose **File > Open Folder** and open this folder,
   `projects/rfp-answer-desk` (not the whole repository).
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

3. Open <http://127.0.0.1:5000> and click **Load sample data**.
4. Stop the app with `Ctrl+C`.

To start with F5 instead: press `Ctrl+Shift+P`, choose **Python: Select
Interpreter**, pick the one in `.venv`, then press F5. If port 5000 is busy
(on a Mac, AirPlay may use it), set another one first: `$env:PORT=5001` in
PowerShell or `export PORT=5001` on Mac or Linux.

Tests and evaluation (on Windows use `.venv\Scripts\python`):

```bash
.venv/bin/python -m pytest
.venv/bin/python evaluation/evaluate.py
```

## How it works

| File | Job |
|---|---|
| `answerdesk/extract.py` | Splits the text into sentences and labels them with rules |
| `answerdesk/match.py` | TF-IDF and cosine similarity in plain Python, with example questions for each entry |
| `answerdesk/quantities.py` | Compares times and percentages, and checks AI drafts for invented facts |
| `answerdesk/ai.py` | Optional call to a local Ollama model |
| `answerdesk/store.py` | Saved data (SQLite) |
| `answerdesk/files.py` | Reads Word and PDF files, writes Excel and Word files |
| `answerdesk/web.py` | Pages and approval rules (Flask) |

## Measured result

Three invented RFPs with 80 labelled requirements, 20 of them without a
library entry:

| Check | Result |
|---|---|
| Labelled requirements found | 73 of 80 (91%) |
| Found items that are correct | 73 of 79 (92%) |
| Right entry first: most shared words (simple baseline) | 23 of 60 (38%) |
| Right entry first: this app without example questions | 17 of 60 (28%) |
| Right entry first: this app | 40 of 60 (67%) |
| Right entry in the first three | 51 of 60 (85%) |
| Real gaps marked "possible gap" | 14 of 20 (70%) |
| Real gaps wrongly marked "match" | 0 of 20 |
| Requirements **with** an entry marked "possible gap" | 19 of 60 (32%) |

The rules and cut-offs were set on two other RFPs (`evaluation/dev_*`). A
separate AI agent wrote and labelled the test RFPs without seeing the code.
The test ran once, and the extraction and matching code was not changed after it.

Read these numbers with care. The texts are invented, and AI wrote both the
app and the test, so real RFPs will probably score lower. No person has checked the labels.
The example questions made the biggest difference, not the TF-IDF formula.

## Limits

- It misses requirements. Always check the list of left-out sentences.
- "Possible gap" is often a false alarm. "Match" means the same topic, not that
  you meet the requirement.
- The matcher compares words, not meaning. New wording can fail until you approve it once.
- English only. Scanned PDFs need text recognition (OCR) first. Complex PDF
  layouts can break sentences.
- The number check covers times, clock times and percentages, not money or counts.
- One user, no login. It accepts connections from this computer only. Do not
  put it on the internet: it uses Flask's development server.
- Not tested on Windows or Mac.

## Optional local AI

Install [Ollama](https://ollama.com), run `ollama pull llama3.2:3b`, and use
**Reword with local AI**. As a rough guide, a 3B model needs a laptop with
8 GB of memory or more, and is slow without a graphics card. To use another
model, set `OLLAMA_MODEL`.

The model sees the requirement and one library entry. A draft with a number or
a standard that is not in the entry is thrown away. This check cannot catch
invented claims in plain words, so read each draft. **This part was tested
with a fake Ollama server only, not with a real model.**

## Sample data

Everything in `data/sample_*` and `evaluation/` is invented, including all
company names and answers.

Built with AI assistance (Claude).
