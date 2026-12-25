import io
import unittest
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from docproc import process_files
from humanizer import humanize, Report
from review import revision_diff, writing_report


class ReviewTests(unittest.TestCase):
    def test_zero_preserves_input_and_reports(self):
        text = "  We utilize  tools.\r\n\r\nWe utilize tools.  "
        output, report = humanize(text, 0, {})
        self.assertEqual(output, text)
        self.assertEqual(report.after, report.before)
        self.assertFalse(report.changes)

    def test_lock_rejects_only_expanding_line(self):
        def rewrite(text, flags, style, rng, p, protected, edits):
            edits.append(text)
            return text.replace("use", "make use of").replace("test", "check")

        with patch("humanizer._rewrite_line", rewrite):
            output, report = humanize("  We use it.\r\n\r\n\tWe test it. ", 70, {"Keep word count": True})
        self.assertEqual(output, "  We use it.\r\n\r\n\tWe check it. ")
        self.assertEqual(report.changes, ["We test it."])

    def test_report_counts_within_sentences(self):
        report = writing_report("We test tools. We test tools.\n" + "word " * 31)
        self.assertIn("2 × we test tools", report["Repeated phrases"])
        self.assertIn("2 × we test", report["Repeated openings"])
        self.assertEqual(len(report["Sentences over 30 words"]), 1)

    def test_diff_handles_deletion_and_markup(self):
        markup, percent = revision_diff("one two three four\n<script>", "one")
        self.assertEqual(percent, 80)
        self.assertNotIn("<script>", markup)
        self.assertIn("&lt;script&gt;", markup)

    def test_sparse_excel(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet["A1"] = "We utilize several useful tools today."
        sheet["AZ2500"] = "=SUM(1,2)"
        data = io.BytesIO()
        workbook.save(data)
        _, results, count = process_files(
            [("sample.xlsx", data.getvalue())],
            lambda s: (s.replace("utilize", "use"), Report(changes=["use"])),
        )
        self.assertEqual(count, 1)
        self.assertIn("Sheet!A1: We use", results[0].preview_after)
        self.assertEqual(load_workbook(io.BytesIO(results[0].data)).active["AZ2500"].value, "=SUM(1,2)")


if __name__ == "__main__":
    unittest.main()
