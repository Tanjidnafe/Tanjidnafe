# Banglish Inbox Sorter

Small online shops in Bangladesh get many repeated messages in Banglish:
"dam koto?", "delivery charge koto?", "amar order kothay?". This tool reads
messages from a CSV file, guesses what each one is about, and suggests a draft
reply for simple questions. Unclear messages, complaints and payments go to a
person. **It never sends anything.**

It uses Python's standard library only: no paid API, no internet, no installs.

## Run it

Needs Python 3 (tested on 3.13). From this folder:

```bash
python3 sorter.py sort data/sample_inbox.csv --out sorted.csv
python3 sorter.py evaluate
python3 -m unittest discover -s tests
```

Your own inbox file needs the columns `id,message`. Edit `data/replies.json`
to change the drafts. To add training examples, use your own file with the
columns `text,label` and pass `--train yourfile.csv`.

## How it works

1. Clean the text: `Daaam KOTOOO??` becomes `dam koto`.
2. Split it into words and 3-4 letter pieces, so spelling variants overlap.
3. Weight the pieces with TF-IDF, then average the examples of each label.
4. Compare a new message with each average using cosine similarity.
5. If the best two labels are too close, send the message to a person. This
   cut-off is chosen by leave-one-out checks on the training file only.

Labels: price, availability, delivery, order_status, complaint, payment.

## Result on sample data

| Check | Result |
|---|---|
| All 30 test messages | 28 correct (93%) |
| Messages the model was confident about | 27 of 28 correct (96%) |
| Sent to a person as unclear | 2 of 30 |

**All files named `data/sample_*` are invented, not real customer messages.**
The training and test messages came from the same author, so expect lower
accuracy on a real inbox. 30 messages is also too few for a firm number.

## Limits

- One confident mistake in the test: "eta ki ekhon paoa jay" (availability)
  was read as order_status. Check drafts before sending them.
- Messages in Bengali script always go to a person with the sample training data.
- A message with two questions gets one label at most.
- A complaint in unfamiliar words can be read as another label.
- Phone masking covers common Bangladeshi mobile formats only. Names, addresses
  and other details stay in the output, so do not upload real inbox files.
- It reads CSV files only. It does not connect to Facebook or WhatsApp.

Built with AI assistance (Claude).
