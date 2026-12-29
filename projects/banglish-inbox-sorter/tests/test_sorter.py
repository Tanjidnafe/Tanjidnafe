import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sorter  # noqa: E402


class SorterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = sorter.train(sorter.DATA / "sample_training.csv")
        cls.replies = json.loads((sorter.DATA / "replies.json").read_text("utf-8"))

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sorter.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_normalise_squeezes_letters_but_not_digits(self):
        self.assertEqual(sorter.normalise("Daaam KOTOOO??"), "dam koto")
        self.assertEqual(sorter.normalise("order 1003"), "order 1003")

    def test_spelling_variant_gets_same_intent(self):
        self.assertEqual(self.model.predict("daaam kotooo vai")[0], "price")

    def test_clear_question_gets_a_draft(self):
        result = sorter.triage(self.model, "delivery charge koto", self.replies)
        self.assertEqual(result[0], "delivery")
        self.assertEqual(result[2:], ("draft", self.replies["delivery"]))

    def test_complaint_and_payment_never_get_a_draft(self):
        replies = dict(self.replies, complaint="x", payment="x")
        for text, label in (("refund chai", "complaint"),
                            ("bkash number ta den", "payment")):
            guess, _, route, draft = sorter.triage(self.model, text, replies)
            self.assertEqual((guess, route, draft), (label, "human", ""))

    def test_unknown_script_blank_and_symbols_go_to_human(self):
        for text in ("দাম কত", "", "???", "qqq zzz"):
            self.assertEqual(sorter.triage(self.model, text, self.replies)[2:],
                             ("human", ""), text)

    def test_phone_masked_and_formula_blocked(self):
        for phone in ("01700000000", "+8801700000000", "01700-000000"):
            self.assertEqual(sorter.safe_cell(f"call {phone}"), "call [phone]")
        self.assertEqual(sorter.safe_cell("=1+1"), "'=1+1")

    def test_thresholds_are_strict_enough_on_training_data(self):
        rows = sorter.read_rows(sorter.DATA / "sample_training.csv", ("text", "label"))
        kept = [ok for score, margin, ok in sorter.leave_one_out(rows)
                if score >= self.model.min_score and margin >= self.model.min_margin]
        self.assertGreaterEqual(sum(kept) / len(kept), 0.9)

    def test_sort_command_writes_every_row(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "out.csv"
            code, _, _ = self.run_cli("sort", sorter.DATA / "sample_inbox.csv", "--out", out)
            self.assertEqual(code, 0)
            with open(out, encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 9)
        self.assertNotIn("01700000000", str(rows))

    def test_evaluate_refuses_leaked_test_data(self):
        code, _, err = self.run_cli("evaluate", "--test", sorter.DATA / "sample_training.csv")
        self.assertEqual(code, 1)
        self.assertIn("share a message", err)

    def test_bad_file_gives_clean_error(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "bad.csv"
            bad.write_text("a,b\n1,2\n", encoding="utf-8")
            code, _, err = self.run_cli("sort", bad)
        self.assertEqual(code, 1)
        self.assertIn("missing column", err)


if __name__ == "__main__":
    unittest.main()
